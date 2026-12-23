"""Connector registry enabling dynamic lookup and SDK extensibility."""

from __future__ import annotations

from typing import Any, Dict, List, Type

from app.connectors.base import BaseConnector
from app.connectors.enterprise_connectors import (
    CloudStorageConnector,
    MongoDBConnector,
    MySQLConnector,
    RestAPIConnector,
    SFTPConnector,
    SQLDatabaseConnector,
    WebhookConnector,
)
from app.connectors.mssql_connector import MSSQLConnector
from app.connectors.warehouse_connectors import (
    BigQueryConnector,
    DatabricksConnector,
    RedshiftConnector,
    SnowflakeConnector,
)
from app.connectors.file_connectors import (
    CSVConnector,
    ExcelConnector,
    JSONConnector,
    XMLConnector,
    SQLiteConnector,
)


class ConnectorRegistry:
    def __init__(self) -> None:
        self._registry: Dict[str, Type[BaseConnector]] = {}

    def register(self, connector_cls: Type[BaseConnector]) -> None:
        self._registry[connector_cls.source_type] = connector_cls

    def get(self, source_type: str) -> Type[BaseConnector]:
        if source_type not in self._registry:
            raise KeyError(f"Unsupported connector type: '{source_type}'")
        return self._registry[source_type]

    def create(self, source_type: str, config: Dict[str, Any], credentials: Dict[str, Any] | None = None) -> BaseConnector:
        cls = self.get(source_type)
        return cls(config=config, credentials=credentials)

    def list_catalog(self) -> List[Dict[str, Any]]:
        return [cls.metadata() for cls in self._registry.values()]


registry = ConnectorRegistry()
for _cls in (
    CSVConnector,
    ExcelConnector,
    JSONConnector,
    XMLConnector,
    SQLiteConnector,
    SQLDatabaseConnector,
    MySQLConnector,
    MSSQLConnector,
    MongoDBConnector,
    RestAPIConnector,
    WebhookConnector,
    SFTPConnector,
    CloudStorageConnector,
    SnowflakeConnector,
    BigQueryConnector,
    RedshiftConnector,
    DatabricksConnector,
):
    registry.register(_cls)
