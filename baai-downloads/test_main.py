import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from main import huggingface, modelscope, public_counts


class DownloadTests(unittest.TestCase):
    def test_hf_uses_all_time(self):
        api = Mock()
        api.list_datasets.return_value = [SimpleNamespace(
            id="BAAI/a", downloads=10, downloads_all_time=123, private=False)]
        self.assertEqual(huggingface(api, "BAAI", "datasets"), {"BAAI/a": 123})
        self.assertIn("downloadsAllTime", api.list_datasets.call_args.kwargs["expand"])

    def test_scope_and_missing_values(self):
        items = [("BAAI/a", False, 0), ("BAAI/b", True, 20), ("BAAI2/a", False, 7)]
        self.assertEqual(public_counts(items, "BAAI"), {"BAAI/a": 0})
        with self.assertRaises(ValueError):
            public_counts([("BAAI/a", False, None)], "BAAI")

    @patch("main.time.sleep")
    def test_ms_pagination_and_duplicates(self, sleep):
        def page(ids):
            response = Mock()
            response.json.return_value = {"success": True, "data": {
                "total_count": 51, "models": [
                    {"id": f"BAAI/{i}", "downloads": i, "private": False} for i in ids]}}
            return response
        client = Mock()
        client.get.side_effect = [page(range(50)), page([50])]
        self.assertEqual(len(modelscope(client, "BAAI", "models")), 51)
        for tail in ([49], []):
            client.get.side_effect = [page(range(50)), page(tail)]
            with self.assertRaises(ValueError):
                modelscope(client, "BAAI", "models")
