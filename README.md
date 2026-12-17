# 智源模型和数据集下载量

运行一次即可获取 Hugging Face 与 ModelScope 中国站上指定账号的公开模型和数据集，生成一个 Excel 文件。只读取公开元数据，无需令牌、旧数据库或 Bash，不下载模型权重和数据集文件。

## 快速开始

安装 [uv](https://docs.astral.sh/uv/getting-started/installation/)，下载并解压本仓库。在 Windows 上双击 `run.bat`，成功后会自动打开报表目录。也可以在项目目录执行以下命令。

```sh
uv run --locked python main.py
```

首次运行需要联网准备 Python 3.12 或更高版本及依赖。之后重复运行同一命令即可。报表保存在 `output/`，文件名带北京时间，历史文件可保留。指定其他保存目录可用 `uv run --locked python main.py --output ./reports`。

## 统计范围

编辑 `accounts.toml` 可增减账号。使用平台账号名，保留大小写，每个平台分别配置。

| 平台 | 默认账号 |
| --- | --- |
| Hugging Face | BAAI、FlagRelease、CofeAI、OmniGen2、RoboCOIN、RealPhysicalAI、HumanCOIN |
| ModelScope | BAAI、RoboCOIN、HumanCOIN |

每个账号都查询模型和数据集。跨平台同名资源各占一行，链接指向对应平台。先列模型，再列数据集，各组按累计下载量降序排列。

| 列名 | 含义 |
| --- | --- |
| 日期 | 本次采集结束日期，北京时间 |
| 名称 | 账号名/资源名 |
| 类型 | 模型或数据集 |
| 链接 | 可点击的公开资源地址 |
| 累计下载量 | 本次查询时平台返回的累计次数 |

## 数据口径与核验

- Hugging Face 沿用 OSLM-Analyst 的 HfApi 按作者列举方式，显式请求 `downloadsAllTime`。旧月报使用的 `downloads` 是近期下载量。两种口径可能不同。
- ModelScope 将原 ms-org-downloads.sh 的公开接口、翻页、精确账号匹配与公开性检查移植到 Python。分别查询 `/openapi/v1/models` 和 `/openapi/v1/datasets` 的 `downloads`，每页 50 条。
- 每次查询生成独立快照。不要把多份报表的累计值相加。资源下架或更名可能导致前后两次的名单变化。各平台独立计数，不代表去重用户数。
- 控制台会显示每个账号、每类资源的条数和下载量。遇到限流或网络错误会重试。若分页不完整、记录重复、缺少累计值或单个 ModelScope 查询超过 3,000 条，程序会报错退出，避免发布残缺结果。检查网络或账号配置后重跑。账号返回零条时，请核对账号拼写。
- 本地离线测试可运行 `uv run --locked python -m unittest -v`。提交源码时保留 uv.lock，排除 .venv 和生成的报表。
