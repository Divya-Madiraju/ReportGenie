"""File-based data connectors: CSV, Excel (.xlsx), JSON, and XML (safe defusedxml)."""

from __future__ import annotations

import csv
import io
import json
import sqlite3
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, List
from xml.etree import ElementTree as ET

import defusedxml.ElementTree as SafeET
import pandas as pd

from app.connectors.base import BaseConnector, ConnectionTestResult


def _resolve_file(path_str: str) -> Path:
    if not path_str:
        raise ValueError("Missing 'file_path' in connector configuration.")
    p = Path(path_str)
    if not p.exists():
        raise FileNotFoundError(f"Source file not found: {p}")
    return p


class CSVConnector(BaseConnector):
    source_type = "csv"
    display_name = "CSV File"
    category = "file"
    description = "Ingest structured tabular data from delimited CSV or TSV files."
    config_fields = [
        {"name": "file_path", "label": "File Path", "type": "text", "required": True},
        {"name": "delimiter", "label": "Delimiter", "type": "text", "default": ","},
        {"name": "encoding", "label": "Encoding", "type": "text", "default": "utf-8"},
    ]

    def test_connection(self) -> ConnectionTestResult:
        t0 = time.perf_counter()
        try:
            rows = self.fetch_records(limit=50)
            ms = int((time.perf_counter() - t0) * 1000)
            return ConnectionTestResult(True, "CSV file readable.", ms, self.infer_schema(rows), len(rows))
        except Exception as exc:
            return ConnectionTestResult(False, str(exc))

    def fetch_records(self, limit: int | None = None) -> List[Dict[str, Any]]:
        delimiter = self.config.get("delimiter", ",") or ","
        encoding = self.config.get("encoding", "utf-8") or "utf-8"
        if "inline_csv" in self.config and self.config["inline_csv"]:
            stream = io.StringIO(self.config["inline_csv"])
            reader = csv.DictReader(stream, delimiter=delimiter)
            rows = [dict(r) for r in reader]
            return rows[:limit] if limit else rows
        path = _resolve_file(self.config.get("file_path", ""))
        with path.open("r", encoding=encoding, newline="") as fh:
            reader = csv.DictReader(fh, delimiter=delimiter)
            rows: List[Dict[str, Any]] = []
            for r in reader:
                rows.append(dict(r))
                if limit and len(rows) >= limit:
                    break
            return rows


class ExcelConnector(BaseConnector):
    source_type = "excel"
    display_name = "Excel Workbook (.xlsx)"
    category = "file"
    description = "Read spreadsheets from Excel .xlsx workbooks via pandas/openpyxl or built-in OOXML parser."
    config_fields = [
        {"name": "file_path", "label": "File Path", "type": "text", "required": True},
        {"name": "sheet_name", "label": "Sheet Name (optional)", "type": "text", "default": ""},
    ]

    def test_connection(self) -> ConnectionTestResult:
        t0 = time.perf_counter()
        try:
            rows = self.fetch_records(limit=50)
            ms = int((time.perf_counter() - t0) * 1000)
            return ConnectionTestResult(True, "Excel workbook readable.", ms, self.infer_schema(rows), len(rows))
        except Exception as exc:
            return ConnectionTestResult(False, str(exc))

    def fetch_records(self, limit: int | None = None) -> List[Dict[str, Any]]:
        path = _resolve_file(self.config.get("file_path", ""))
        sheet = self.config.get("sheet_name") or 0
        try:
            df = pd.read_excel(path, sheet_name=sheet)
            if limit:
                df = df.head(limit)
            return df.where(pd.notna(df), None).to_dict(orient="records")
        except ImportError:
            # Zero-dependency OOXML fallback for .xlsx first sheet
            return _parse_xlsx_stdlib(path, limit=limit)


def _parse_xlsx_stdlib(path: Path, limit: int | None = None) -> List[Dict[str, Any]]:
    ns = {"a": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(path, "r") as zf:
        shared: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = SafeET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.findall("a:si", ns):
                shared.append("".join(t.text or "" for t in si.iterfind(".//a:t", ns)))
        sheet_xml = next((n for n in sorted(zf.namelist()) if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")), None)
        if not sheet_xml:
            return []
        sroot = SafeET.fromstring(zf.read(sheet_xml))
        matrix: List[List[str]] = []
        for row_el in sroot.findall(".//a:sheetData/a:row", ns):
            vals: List[str] = []
            for c in row_el.findall("a:c", ns):
                t_attr = c.attrib.get("t", "")
                v_el = c.find("a:v", ns)
                is_el = c.find("a:is/a:t", ns)
                if is_el is not None:
                    vals.append(is_el.text or "")
                elif v_el is None or v_el.text is None:
                    vals.append("")
                elif t_attr == "s":
                    idx = int(v_el.text)
                    vals.append(shared[idx] if 0 <= idx < len(shared) else "")
                else:
                    vals.append(v_el.text)
            matrix.append(vals)
    if not matrix:
        return []
    headers = [h or f"col_{i}" for i, h in enumerate(matrix[0])]
    records: List[Dict[str, Any]] = []
    for row in matrix[1:]:
        rec = {headers[i]: (row[i] if i < len(row) else None) for i in range(len(headers))}
        records.append(rec)
        if limit and len(records) >= limit:
            break
    return records


class JSONConnector(BaseConnector):
    source_type = "json"
    display_name = "JSON File / Payload"
    category = "file"
    description = "Ingest record arrays or nested JSON documents using an optional dot-path."
    config_fields = [
        {"name": "file_path", "label": "File Path", "type": "text", "required": False},
        {"name": "records_path", "label": "Records Dot-Path", "type": "text", "default": ""},
    ]

    def test_connection(self) -> ConnectionTestResult:
        t0 = time.perf_counter()
        try:
            rows = self.fetch_records(limit=50)
            ms = int((time.perf_counter() - t0) * 1000)
            return ConnectionTestResult(True, "JSON payload valid.", ms, self.infer_schema(rows), len(rows))
        except Exception as exc:
            return ConnectionTestResult(False, str(exc))

    def fetch_records(self, limit: int | None = None) -> List[Dict[str, Any]]:
        if "inline_json" in self.config and self.config["inline_json"]:
            raw = self.config["inline_json"]
            data = json.loads(raw) if isinstance(raw, str) else raw
        else:
            path = _resolve_file(self.config.get("file_path", ""))
            data = json.loads(path.read_text(encoding="utf-8"))
        records_path = (self.config.get("records_path") or "").strip()
        if records_path:
            for part in records_path.split("."):
                if isinstance(data, dict):
                    data = data.get(part, [])
        if isinstance(data, dict):
            data = [data]
        if not isinstance(data, list):
            raise ValueError("JSON payload must resolve to a list of objects.")
        rows = [r if isinstance(r, dict) else {"value": r} for r in data]
        return rows[:limit] if limit else rows


class XMLConnector(BaseConnector):
    source_type = "xml"
    display_name = "XML File (Safe Parser)"
    category = "file"
    description = "Parse repeating XML record elements safely using defusedxml (XXE-protected)."
    config_fields = [
        {"name": "file_path", "label": "File Path", "type": "text", "required": True},
        {"name": "record_tag", "label": "Record Element Tag", "type": "text", "default": "record"},
    ]

    def test_connection(self) -> ConnectionTestResult:
        t0 = time.perf_counter()
        try:
            rows = self.fetch_records(limit=50)
            ms = int((time.perf_counter() - t0) * 1000)
            return ConnectionTestResult(True, "XML parsed safely.", ms, self.infer_schema(rows), len(rows))
        except Exception as exc:
            return ConnectionTestResult(False, str(exc))

    def fetch_records(self, limit: int | None = None) -> List[Dict[str, Any]]:
        if "inline_xml" in self.config and self.config["inline_xml"]:
            root = SafeET.fromstring(self.config["inline_xml"])
        else:
            path = _resolve_file(self.config.get("file_path", ""))
            root = SafeET.parse(str(path)).getroot()
        tag = self.config.get("record_tag") or ""
        elements = root.findall(f".//{tag}") if tag else list(root)
        rows: List[Dict[str, Any]] = []
        for el in elements:
            rec: Dict[str, Any] = dict(el.attrib)
            for child in el:
                rec[child.tag] = child.text
            if not rec and el.text and el.text.strip():
                rec["value"] = el.text.strip()
            rows.append(rec)
            if limit and len(rows) >= limit:
                break
        return rows


class SQLiteConnector(BaseConnector):
    source_type = "sqlite"
    display_name = "SQLite Database"
    category = "database"
    description = "Query local SQLite databases in read-only safe mode."
    config_fields = [
        {"name": "db_path", "label": "Database File Path", "type": "text", "required": True},
        {"name": "table_name", "label": "Table Name", "type": "text", "required": True},
    ]

    def test_connection(self) -> ConnectionTestResult:
        t0 = time.perf_counter()
        try:
            rows = self.fetch_records(limit=25)
            ms = int((time.perf_counter() - t0) * 1000)
            return ConnectionTestResult(True, "SQLite connection succeeded.", ms, self.infer_schema(rows), len(rows))
        except Exception as exc:
            return ConnectionTestResult(False, str(exc))

    def fetch_records(self, limit: int | None = None) -> List[Dict[str, Any]]:
        db_path = _resolve_file(self.config.get("db_path", ""))
        table = str(self.config.get("table_name", "")).strip()
        if not table or not table.replace("_", "").isalnum():
            raise ValueError("Invalid SQLite table name.")
        conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            sql = f'SELECT * FROM "{table}"' + (f" LIMIT {int(limit)}" if limit else "")
            cur = conn.execute(sql)
            return [dict(row) for row in cur.fetchall()]
        finally:
            conn.close()
