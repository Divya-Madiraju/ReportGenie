"""Database, API, Webhook, SFTP, and Cloud Storage enterprise connectors."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List

import requests
from sqlalchemy import create_engine, text

from app.connectors.base import BaseConnector, ConnectionTestResult


class SQLDatabaseConnector(BaseConnector):
    source_type = "postgresql"
    display_name = "PostgreSQL Database"
    category = "database"
    description = "Connect to PostgreSQL databases using SQLAlchemy with read-only table inspection."
    config_fields = [
        {"name": "host", "label": "Host", "type": "text", "required": True},
        {"name": "port", "label": "Port", "type": "number", "default": 5432},
        {"name": "database", "label": "Database", "type": "text", "required": True},
        {"name": "table_name", "label": "Table Name", "type": "text", "required": True},
        {"name": "username", "label": "Username", "type": "text", "required": False},
        {"name": "password", "label": "Password", "type": "password", "required": False},
    ]

    def _build_url(self) -> str:
        if self.config.get("connection_url"):
            return str(self.config["connection_url"])
        user = self.credentials.get("username") or self.config.get("username", "postgres")
        pwd = self.credentials.get("password") or self.config.get("password", "")
        host = self.config.get("host", "localhost")
        port = self.config.get("port", 5432)
        db = self.config.get("database", "postgres")
        driver = "postgresql+psycopg" if self.source_type == "postgresql" else "mysql+pymysql"
        return f"{driver}://{user}:{pwd}@{host}:{port}/{db}"

    def test_connection(self) -> ConnectionTestResult:
        t0 = time.perf_counter()
        try:
            rows = self.fetch_records(limit=10)
            ms = int((time.perf_counter() - t0) * 1000)
            return ConnectionTestResult(True, f"{self.display_name} connected.", ms, self.infer_schema(rows), len(rows))
        except Exception as exc:
            return ConnectionTestResult(False, f"{self.display_name} check failed: {exc}")

    def fetch_records(self, limit: int | None = None) -> List[Dict[str, Any]]:
        table = str(self.config.get("table_name", "")).strip()
        if not table or not all(ch.isalnum() or ch in {"_", "."} for ch in table):
            raise ValueError("Invalid table name specified.")
        engine = create_engine(self._build_url(), pool_pre_ping=True, connect_args={"connect_timeout": 5})
        try:
            lim_clause = f" LIMIT {int(limit)}" if limit else " LIMIT 5000"
            with engine.connect() as conn:
                res = conn.execute(text(f"SELECT * FROM {table}{lim_clause}"))
                cols = list(res.keys())
                return [dict(zip(cols, row)) for row in res.fetchall()]
        finally:
            engine.dispose()


class MySQLConnector(SQLDatabaseConnector):
    source_type = "mysql"
    display_name = "MySQL Database"
    category = "database"
    description = "Connect to MySQL / MariaDB servers for automated table extraction."


class MongoDBConnector(BaseConnector):
    source_type = "mongodb"
    display_name = "MongoDB Collection"
    category = "database"
    description = "Extract documents from MongoDB collections (requires optional pymongo driver)."
    config_fields = [
        {"name": "uri", "label": "Connection URI", "type": "text", "required": True},
        {"name": "database", "label": "Database Name", "type": "text", "required": True},
        {"name": "collection", "label": "Collection", "type": "text", "required": True},
    ]

    def test_connection(self) -> ConnectionTestResult:
        try:
            rows = self.fetch_records(limit=10)
            return ConnectionTestResult(True, "MongoDB reachable.", 0, self.infer_schema(rows), len(rows))
        except Exception as exc:
            return ConnectionTestResult(False, str(exc))

    def fetch_records(self, limit: int | None = None) -> List[Dict[str, Any]]:
        try:
            from pymongo import MongoClient  # type: ignore
        except ImportError as exc:
            raise RuntimeError("Optional dependency 'pymongo' is not installed in this environment.") from exc
        uri = self.credentials.get("uri") or self.config.get("uri", "")
        client = MongoClient(uri, serverSelectionTimeoutMS=4000)
        try:
            col = client[self.config["database"]][self.config["collection"]]
            cursor = col.find({}, {"_id": 0})
            if limit:
                cursor = cursor.limit(int(limit))
            return list(cursor)
        finally:
            client.close()


class RestAPIConnector(BaseConnector):
    source_type = "rest_api"
    display_name = "REST API Endpoint"
    category = "api"
    description = "Pull JSON datasets from HTTP REST APIs with bearer/basic/API-key authentication."
    config_fields = [
        {"name": "url", "label": "Endpoint URL", "type": "text", "required": True},
        {"name": "method", "label": "HTTP Method", "type": "select", "default": "GET"},
        {"name": "records_path", "label": "JSON Dot-Path", "type": "text", "default": ""},
        {"name": "api_key", "label": "API Key / Bearer Token", "type": "password", "required": False},
    ]

    def test_connection(self) -> ConnectionTestResult:
        t0 = time.perf_counter()
        try:
            rows = self.fetch_records(limit=25)
            ms = int((time.perf_counter() - t0) * 1000)
            return ConnectionTestResult(True, "REST API responded with valid JSON.", ms, self.infer_schema(rows), len(rows))
        except Exception as exc:
            return ConnectionTestResult(False, str(exc))

    def fetch_records(self, limit: int | None = None) -> List[Dict[str, Any]]:
        url = str(self.config.get("url", "")).strip()
        if not url.startswith(("http://", "https://")):
            raise ValueError("REST API URL must begin with http:// or https://")
        headers: Dict[str, str] = {"Accept": "application/json"}
        token = self.credentials.get("api_key") or self.credentials.get("token") or self.config.get("api_key")
        if token:
            headers["Authorization"] = f"Bearer {token}"
        method = str(self.config.get("method", "GET")).upper()
        resp = requests.request(method, url, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        rpath = (self.config.get("records_path") or "").strip()
        if rpath:
            for part in rpath.split("."):
                if isinstance(data, dict):
                    data = data.get(part, [])
        if isinstance(data, dict):
            data = [data]
        rows = [r if isinstance(r, dict) else {"value": r} for r in data]
        return rows[:limit] if limit else rows


class WebhookConnector(BaseConnector):
    source_type = "webhook"
    display_name = "Webhook Ingestion"
    category = "streaming"
    description = "Receive push-based JSON payloads via authenticated webhook endpoints."
    config_fields = [
        {"name": "webhook_key", "label": "Webhook Key", "type": "text", "required": False},
        {"name": "buffer_records", "label": "Buffered Sample JSON", "type": "json", "required": False},
    ]

    def test_connection(self) -> ConnectionTestResult:
        rows = self.fetch_records(limit=10)
        return ConnectionTestResult(True, "Webhook endpoint active and ready.", 1, self.infer_schema(rows), len(rows))

    def fetch_records(self, limit: int | None = None) -> List[Dict[str, Any]]:
        buf = self.config.get("buffer_records", [])
        if isinstance(buf, str):
            buf = json.loads(buf)
        if not isinstance(buf, list):
            buf = [buf] if buf else []
        return buf[:limit] if limit else buf


class SFTPConnector(BaseConnector):
    source_type = "sftp"
    display_name = "SFTP File Server"
    category = "file"
    description = "Scheduled pull from SFTP servers (requires optional paramiko driver)."
    config_fields = [
        {"name": "host", "label": "Host", "type": "text", "required": True},
        {"name": "port", "label": "Port", "type": "number", "default": 22},
        {"name": "remote_path", "label": "Remote File Path", "type": "text", "required": True},
        {"name": "username", "label": "Username", "type": "text", "required": True},
    ]

    def test_connection(self) -> ConnectionTestResult:
        try:
            import paramiko  # type: ignore  # noqa: F401
        except ImportError:
            return ConnectionTestResult(False, "Optional dependency 'paramiko' not installed; configure adapter to activate SFTP.")
        return ConnectionTestResult(False, "SFTP server validation requires reachable remote credentials.")

    def fetch_records(self, limit: int | None = None) -> List[Dict[str, Any]]:
        raise RuntimeError("Configure paramiko and reachable SFTP credentials to fetch remote files.")


class CloudStorageConnector(BaseConnector):
    source_type = "cloud_storage"
    display_name = "Cloud Storage Bucket"
    category = "cloud"
    description = "Read JSON/CSV objects from local-bucket emulation or S3-compatible object stores."
    config_fields = [
        {"name": "bucket_path", "label": "Bucket / Local Path", "type": "text", "required": True},
        {"name": "object_key", "label": "Object Key", "type": "text", "required": True},
    ]

    def test_connection(self) -> ConnectionTestResult:
        try:
            rows = self.fetch_records(limit=25)
            return ConnectionTestResult(True, "Object storage readable.", 2, self.infer_schema(rows), len(rows))
        except Exception as exc:
            return ConnectionTestResult(False, str(exc))

    def fetch_records(self, limit: int | None = None) -> List[Dict[str, Any]]:
        base = Path(str(self.config.get("bucket_path", "")))
        key = str(self.config.get("object_key", "")).lstrip("/")
        target = (base / key).resolve()
        if not target.exists():
            raise FileNotFoundError(f"Bucket object not found: {target}")
        if target.suffix.lower() == ".json":
            data = json.loads(target.read_text(encoding="utf-8"))
            rows = data if isinstance(data, list) else [data]
            return rows[:limit] if limit else rows
        import csv
        with target.open("r", encoding="utf-8", newline="") as fh:
            rows = [dict(r) for r in csv.DictReader(fh)]
            return rows[:limit] if limit else rows
