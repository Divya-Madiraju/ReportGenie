# Connector SDK Development Guide

ReportGenie's data source layer is designed for straightforward extension.

## Creating a Custom Connector

1. Subclass `BaseConnector` from `app.connectors.base`.
2. Define `source_type`, `display_name`, `category`, `description`, and `config_fields`.
3. Implement `test_connection()` returning a `ConnectionTestResult`.
4. Implement `fetch_records(limit=None)` returning a list of JSON-serializable dictionaries.
5. Register your class in `app/connectors/registry.py`:

```python
from app.connectors.base import BaseConnector, ConnectionTestResult
from app.connectors.registry import registry

class CustomERPConnector(BaseConnector):
    source_type = "custom_erp"
    display_name = "Custom ERP"
    category = "enterprise"
    description = "Sync ledger records from internal ERP."
    config_fields = [{"name": "endpoint", "label": "ERP Endpoint", "type": "text", "required": True}]

    def test_connection(self) -> ConnectionTestResult:
        rows = self.fetch_records(limit=10)
        return ConnectionTestResult(True, "ERP reachable", 12, self.infer_schema(rows), len(rows))

    def fetch_records(self, limit=None):
        return [{"account": "4000", "amount": 12500.0}]

registry.register(CustomERPConnector)
```

Once registered, the connector automatically appears in `GET /api/v1/datasources/catalog` and the frontend Data Sources page.
