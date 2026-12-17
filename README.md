# knack-py

[![CI](https://github.com/rahmatanik/knack-py/actions/workflows/ci.yml/badge.svg)](https://github.com/rahmatanik/knack-py/actions/workflows/ci.yml) ![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white) ![Stdlib only](https://img.shields.io/badge/dependencies-stdlib%20only-brightgreen) ![License](https://img.shields.io/badge/license-MIT-blue)

A small, dependency-free Python client for the [Knack](https://www.knack.com/) object-based REST API —
handy for syncing Knack databases with CRMs, spreadsheets and automation scripts.

- Auto-pagination (`iter_records`) — no more manual `page` loops
- Fluent **filter builder** that validates Knack operators
- `upsert()` by any field (e.g. email)
- Automatic retry on **429 Too Many Requests** honoring `Retry-After`
- Pluggable transport → fully unit-tested without network

## Usage

```python
from knack import KnackClient, Filter

knack = KnackClient(app_id="YOUR_APP_ID", api_key="YOUR_REST_API_KEY")

active = Filter.all().where("field_12", "is", "Active").where("field_15", "is after", "01/01/2026")
for record in knack.iter_records("object_3", filters=active, sort_field="field_1"):
    print(record["id"], record.get("field_1"))

action, rec = knack.upsert("object_3", "field_5", "jane@example.com", {"field_1": "Jane Doe"})
```

> Object-based requests use your REST API key and bypass page permissions — run them on a server, never in the browser.

## API

| Method | Endpoint |
|---|---|
| `get_page(obj, page, rows_per_page, filters, sort_field)` | `GET /objects/{obj}/records` |
| `iter_records(obj, ...)` / `all_records(...)` | all pages |
| `get / create / update / delete` | `/objects/{obj}/records/{id}` |
| `upsert(obj, field, value, fields)` | filter + update/create |

## Development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e .
python -m unittest discover -s tests -v
```

## License

MIT © Rahmat Ullah
