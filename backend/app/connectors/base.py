"""BaseConnector abstract SDK interface and ConnectorResult contracts."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class ConnectionTestResult:
    ok: bool
    message: str
    latency_ms: int = 0
    detected_schema: List[Dict[str, str]] = field(default_factory=list)
    sample_row_count: int = 0


class BaseConnector(ABC):
    """Abstract base class for every ReportGenie data source connector.

    Developers implementing custom connectors should subclass BaseConnector,
    declare `source_type`, `display_name`, `category`, and `config_fields`,
    and register the class with `ConnectorRegistry`.
    """

    source_type: str = "base"
    display_name: str = "Base Connector"
    category: str = "custom"
    description: str = ""
    config_fields: List[Dict[str, Any]] = []

    def __init__(self, config: Dict[str, Any], credentials: Dict[str, Any] | None = None):
        self.config = config or {}
        self.credentials = credentials or {}

    @abstractmethod
    def test_connection(self) -> ConnectionTestResult:
        """Verify reachability, authentication, and basic readability."""

    @abstractmethod
    def fetch_records(self, limit: int | None = None) -> List[Dict[str, Any]]:
        """Read records as a list of JSON-serializable dictionaries."""

    def infer_schema(self, records: List[Dict[str, Any]]) -> List[Dict[str, str]]:
        if not records:
            return []
        keys: List[str] = []
        seen = set()
        for row in records[:200]:
            for k in row.keys():
                if k not in seen:
                    seen.add(k)
                    keys.append(k)
        schema: List[Dict[str, str]] = []
        for k in keys:
            sample_vals = [r.get(k) for r in records[:200] if r.get(k) is not None and r.get(k) != ""]
            dtype = _infer_value_type(sample_vals)
            schema.append({"name": str(k), "type": dtype})
        return schema

    @classmethod
    def metadata(cls) -> Dict[str, Any]:
        return {
            "source_type": cls.source_type,
            "display_name": cls.display_name,
            "category": cls.category,
            "description": cls.description,
            "config_fields": cls.config_fields,
        }


def _infer_value_type(values: List[Any]) -> str:
    if not values:
        return "string"
    if all(isinstance(v, bool) for v in values):
        return "boolean"
    if all(isinstance(v, int) and not isinstance(v, bool) for v in values):
        return "integer"
    if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in values):
        return "float"
    # Check numeric strings
    num_ok = 0
    date_ok = 0
    for v in values[:50]:
        s = str(v).strip()
        try:
            float(s.replace(",", ""))
            num_ok += 1
        except ValueError:
            pass
        if len(s) >= 8 and (s[4:5] == "-" or s[2:3] == "/"):
            date_ok += 1
    if num_ok == len(values[:50]):
        return "float"
    if date_ok >= max(1, int(len(values[:50]) * 0.8)):
        return "date"
    return "string"
