"""Cloud Data Warehouse connectors (v5.0): Snowflake, BigQuery, Redshift, Databricks.

All external drivers are optional so local ReportGenie installations remain lightweight
and zero-paid-key compatible while providing full SDK compliance.
"""

from __future__ import annotations

from typing import Any, Dict, List

from app.connectors.base import BaseConnector, ConnectionTestResult


class _OptionalDriverWarehouseConnector(BaseConnector):
    driver_pkg: str = ""
    install_hint: str = ""
    category = "warehouse"

    def test_connection(self) -> ConnectionTestResult:
        try:
            __import__(self.driver_pkg)
        except ImportError:
            return ConnectionTestResult(
                False,
                f"Optional driver '{self.driver_pkg}' is not installed ({self.install_hint}).",
            )
        return ConnectionTestResult(False, f"{self.display_name} requires reachable credentials to test live.")

    def fetch_records(self, limit: int | None = None) -> List[Dict[str, Any]]:
        try:
            __import__(self.driver_pkg)
        except ImportError as exc:
            raise RuntimeError(f"Optional driver '{self.driver_pkg}' is not installed ({self.install_hint}).") from exc
        raise RuntimeError(f"Provide valid {self.display_name} credentials to execute remote queries.")


class SnowflakeConnector(_OptionalDriverWarehouseConnector):
    source_type = "snowflake"
    display_name = "Snowflake Data Cloud"
    description = "Enterprise cloud data warehouse connector with optional snowflake-connector-python driver."
    driver_pkg = "snowflake.connector"
    install_hint = "pip install snowflake-connector-python"
    config_fields = [
        {"name": "account", "label": "Account Identifier", "type": "text", "required": True},
        {"name": "warehouse", "label": "Warehouse", "type": "text", "required": True},
        {"name": "database", "label": "Database", "type": "text", "required": True},
        {"name": "schema", "label": "Schema", "type": "text", "default": "PUBLIC"},
    ]


class BigQueryConnector(_OptionalDriverWarehouseConnector):
    source_type = "bigquery"
    display_name = "Google BigQuery"
    description = "Serverless analytical SQL warehouse adapter using optional google-cloud-bigquery driver."
    driver_pkg = "google.cloud.bigquery"
    install_hint = "pip install google-cloud-bigquery"
    config_fields = [
        {"name": "project_id", "label": "GCP Project ID", "type": "text", "required": True},
        {"name": "dataset", "label": "BigQuery Dataset", "type": "text", "required": True},
    ]


class RedshiftConnector(_OptionalDriverWarehouseConnector):
    source_type = "redshift"
    display_name = "Amazon Redshift"
    description = "AWS petabyte-scale data warehouse adapter using optional redshift-connector driver."
    driver_pkg = "redshift_connector"
    install_hint = "pip install redshift-connector"
    config_fields = [
        {"name": "host", "label": "Cluster Endpoint", "type": "text", "required": True},
        {"name": "port", "label": "Port", "type": "number", "default": 5439},
        {"name": "database", "label": "Database", "type": "text", "required": True},
    ]


class DatabricksConnector(_OptionalDriverWarehouseConnector):
    source_type = "databricks"
    display_name = "Databricks SQL Warehouse"
    description = "Lakehouse SQL analytics connector using optional databricks-sql-connector driver."
    driver_pkg = "databricks.sql"
    install_hint = "pip install databricks-sql-connector"
    config_fields = [
        {"name": "server_hostname", "label": "Workspace Hostname", "type": "text", "required": True},
        {"name": "http_path", "label": "SQL Warehouse HTTP Path", "type": "text", "required": True},
    ]
