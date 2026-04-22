from __future__ import annotations

import csv
import json
from datetime import datetime

from config import DATA_PATH, SCHEMA_CONFIG_PATH


def build_schema_config() -> dict:
    """
    Reads DATA_PATH, infers column types from the first data row, and writes
    schema_config.json next to the CSV.  Re-runs every time the app starts so
    it stays in sync if the CSV changes.
    """
    with DATA_PATH.open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        headers = next(reader)
        first_row = next(reader, [])

    string_cols: list[str] = []
    numeric_cols: list[str] = []
    for col, val in zip(headers, first_row):
        try:
            float(val.replace(",", ""))
            numeric_cols.append(col)
        except ValueError:
            string_cols.append(col)

    schema = {
        "csv_path": str(DATA_PATH.resolve()),
        "all_columns": headers,
        "string_columns": string_cols,
        "numeric_columns": numeric_cols,
        "generated_at": datetime.now().isoformat(),
    }
    SCHEMA_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    SCHEMA_CONFIG_PATH.write_text(json.dumps(schema, indent=2), encoding="utf-8")
    return schema


# Built once at import-time; always reflects the live CSV columns.
schema_config = build_schema_config()
