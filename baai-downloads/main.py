"""Fetch public repositories and write one complete, dated Excel snapshot."""
import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import sys
import tempfile
import time
import tomllib

import httpx
from huggingface_hub import HfApi
import xlsxwriter

ROOT = Path(__file__).resolve().parent
CST = timezone(timedelta(hours=8))
TYPES = {"models": "模型", "datasets": "数据集"}
MS = "https://modelscope.cn"
HF = "https://huggingface.co"


def retry(fetch):
    for attempt in range(4):
        try:
            return fetch()
        except httpx.HTTPError as exc:
            response = getattr(exc, "response", None)
            delay = 2 ** attempt
            if response is not None:
                if response.status_code not in (408, 429, 500, 502, 503, 504):
                    raise
                wait = response.headers.get("Retry-After", "")
                if wait.isdigit():
                    delay = max(delay, int(wait))
            if attempt == 3:
                raise
            print(f"请求失败，{delay} 秒后重试", file=sys.stderr)
            time.sleep(delay)


def public_counts(records, owner):
    counts = {}
    for rid, private, count in records:
        if private or not rid.startswith(owner + "/"):
            continue
        if type(count) is not int or count < 0:
            raise ValueError(f"{rid} 缺少有效的累计下载量，请重试")
        if rid in counts:
            raise ValueError(f"分页结果重复，请重试：{rid}")
        counts[rid] = count
    return counts


def huggingface(api, owner, kind):
    # Retry a whole listing: a failed generator may be exhausted afterwards.
    listing = api.list_models if kind == "models" else api.list_datasets
    def collect():
        items = listing(author=owner, expand=["downloadsAllTime", "private"])
        return public_counts(((x.id, x.private, x.downloads_all_time) for x in items), owner)
    return retry(collect)


def modelscope(client, owner, kind):
    records = []
    expected = None
    for page in range(1, 61):
        def fetch():
            response = client.get(f"{MS}/openapi/v1/{kind}", params={
                "owner": owner, "page_size": 50, "page_number": page})
            response.raise_for_status()
            return response.json()
        body = retry(fetch)
        if not body.get("success"):
            raise ValueError(body.get("message") or "ModelScope 查询失败")
        data = body["data"]
        total = data["total_count"]
        if total > 3000:
            raise ValueError("超过 ModelScope 3000 条分页上限，无法生成完整报表")
        if expected is None:
            expected = total
        if total != expected:
            raise ValueError("分页期间资源数变化，请重试")
        batch = data.get(kind) or []
        records.extend((x["id"], x.get("private"), x.get("downloads")) for x in batch)
        if len(records) >= total or not batch:
            break
        time.sleep(0.35)
    if len(records) != expected or len({r[0] for r in records}) != expected:
        raise ValueError("ModelScope 分页缺失或重复，请重试")
    return public_counts(records, owner)


def collect(accounts):
    api = HfApi(endpoint=HF, token=False)
    rows = []
    with httpx.Client(timeout=40, follow_redirects=True) as client:
        for platform in ("huggingface", "modelscope"):
            owners = accounts[platform]
            if not owners or len(owners) != len(set(owners)):
                raise ValueError(f"{platform} 账号列表为空或重复")
            for owner in owners:
                if not re.fullmatch(r"[A-Za-z0-9_.-]+", owner):
                    raise ValueError(f"请检查账号名 {owner}")
                for kind, label in TYPES.items():
                    print(f"{platform} / {owner} / {label}", end=" ... ", flush=True)
                    if platform == "huggingface":
                        counts = huggingface(api, owner, kind)
                        base = HF if kind == "models" else HF + "/datasets"
                    else:
                        counts = modelscope(client, owner, kind)
                        base = f"{MS}/{kind}"
                        time.sleep(0.35)
                    print(f"{len(counts)} 条，{sum(counts.values()):,} 次", flush=True)
                    rows.extend((rid, label, f"{base}/{rid}", count)
                                for rid, count in counts.items())
    if not rows or len({r[2] for r in rows}) != len(rows):
        raise ValueError("结果为空或链接重复，请检查账号配置")
    return sorted(rows, key=lambda r: (r[1] != "模型", -r[3], r[0], r[2]))


def export(rows, folder, now):
    folder.mkdir(exist_ok=True, parents=True)
    target = folder / f"BAAI_模型和数据集累计下载量_{now:%Y%m%d_%H%M%S}.xlsx"
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        path = Path(tmp) / "report.xlsx"
        with xlsxwriter.Workbook(path) as book:
            sheet = book.add_worksheet("BAAI模型和数据集")
            sheet.freeze_panes(1, 1)
            sheet.hide_gridlines(2)
            date_fmt = book.add_format({"num_format": "yyyy-mm-dd"})
            number = book.add_format({"num_format": "#,##0"})
            for col, width in enumerate((16, 66, 12, 83, 21)):
                sheet.set_column(col, col, width)
            sheet.set_row(0, 24)
            for i, (rid, label, link, count) in enumerate(rows, 1):
                sheet.write_datetime(i, 0, now.date(), date_fmt)
                sheet.write_string(i, 1, rid)
                sheet.write_string(i, 2, label)
                if sheet.write_url(i, 3, link) != 0:
                    raise ValueError(f"无法写入链接 {link}")
                sheet.write_number(i, 4, count, number)
            headers = ["日期", "名称", "类型", "链接", "累计下载量"]
            sheet.add_table(0, 0, len(rows), 4, {
                "columns": [{"header": h} for h in headers], "style": "Table Style Light 9"})
        path.replace(target)
    return target


def main():
    parser = argparse.ArgumentParser(description="智源公开模型和数据集累计下载量")
    parser.add_argument("--output", type=Path, default=ROOT / "output", help="报表目录")
    args = parser.parse_args()
    accounts = tomllib.loads((ROOT / "accounts.toml").read_text(encoding="utf-8"))
    rows = collect(accounts)
    path = export(rows, args.output, datetime.now(CST))
    print(f"共 {len(rows)} 条，累计 {sum(r[3] for r in rows):,} 次。报表保存至 {path}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.exit(f"导出失败：{exc}")
