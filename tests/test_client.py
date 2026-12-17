import json
import sys
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from knack import KnackClient, KnackError, Filter, Rule  # noqa: E402


class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, method, url, headers, body):
        self.calls.append((method, url, headers, json.loads(body) if body else None))
        status, payload, hdrs = self.responses.pop(0)
        return status, hdrs, json.dumps(payload).encode()


class FilterTests(unittest.TestCase):
    def test_builder(self):
        f = Filter.any(Rule("field_1", "is", "a")).where("field_2", "is not blank")
        self.assertEqual(f.to_dict(), {"match": "or", "rules": [
            {"field": "field_1", "operator": "is", "value": "a"},
            {"field": "field_2", "operator": "is not blank"}]})

    def test_rejects_unknown_operator(self):
        with self.assertRaises(ValueError):
            Rule("field_1", "equals", 1)


class ClientTests(unittest.TestCase):
    def test_pagination_and_headers(self):
        t = FakeTransport([
            (200, {"total_pages": 2, "records": [{"id": "1"}]}, {}),
            (200, {"total_pages": 2, "records": [{"id": "2"}]}, {}),
        ])
        c = KnackClient("app", "key", transport=t)
        ids = [r["id"] for r in c.iter_records("object_1", filters=Filter().where("field_3", "contains", "x"))]
        self.assertEqual(ids, ["1", "2"])
        method, url, headers, _ = t.calls[1]
        q = parse_qs(urlparse(url).query)
        self.assertEqual(q["page"], ["2"])
        self.assertIn('"operator":"contains"', q["filters"][0])
        self.assertEqual(headers["X-Knack-Application-Id"], "app")

    def test_retries_on_429(self):
        sleeps = []
        t = FakeTransport([(429, {}, {"Retry-After": "2"}), (200, {"id": "9"}, {})])
        c = KnackClient("a", "k", transport=t, sleep=sleeps.append)
        self.assertEqual(c.get("object_1", "9")["id"], "9")
        self.assertEqual(sleeps, [2.0])

    def test_error(self):
        t = FakeTransport([(400, {"errors": [{"message": "bad field"}]}, {})])
        with self.assertRaises(KnackError) as ctx:
            KnackClient("a", "k", transport=t).create("object_1", {"field_9": 1})
        self.assertEqual(ctx.exception.status, 400)

    def test_upsert_creates_when_missing(self):
        t = FakeTransport([(200, {"records": []}, {}), (200, {"id": "new"}, {})])
        action, rec = KnackClient("a", "k", transport=t).upsert("object_1", "field_1", "a@b.com", {"field_2": "Ann"})
        self.assertEqual((action, rec["id"]), ("created", "new"))
        self.assertEqual(t.calls[1][3], {"field_1": "a@b.com", "field_2": "Ann"})


if __name__ == "__main__":
    unittest.main()
