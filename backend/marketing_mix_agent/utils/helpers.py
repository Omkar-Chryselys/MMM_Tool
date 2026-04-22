from __future__ import annotations

import csv
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

# from config import CODE_EXEC_TIMEOUT, SCHEMA_CONFIG_PATH
from marketing_mix_agent.config import CODE_EXEC_TIMEOUT, SCHEMA_CONFIG_PATH


def read_text(path: Path) -> str:
    if path.exists() and path.stat().st_size > 0:
        return path.read_text(encoding="utf-8").strip()
    return ""


def csv_column_names(path: Path) -> list[str]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return next(csv.reader(fh))


def extract_code(text: str) -> str | None:
    """Return the first ```python ... ``` (or bare ```) block from LLM output."""
    match = re.search(r"```(?:python)?\s*\n(.*?)```", text, re.DOTALL)
    if match:
        return match.group(1).strip()
    # Fallback: if the whole response looks like raw Python
    stripped = text.strip()
    if stripped.startswith(("import ", "pd.", "df =")):
        return stripped
    return None


def _get_dynamic_header() -> str:
    """
    Generate data-loading header dynamically from schema config.
    Supports varying column structures across clients and datasets.
    """
    try:
        schema = {}
        if SCHEMA_CONFIG_PATH.exists():
            with open(SCHEMA_CONFIG_PATH, "r") as f:
                schema = json.load(f)
        
        numeric_cols = schema.get("numeric_columns", [])
        numeric_cols_str = ',\n            '.join(f'"{col}"' for col in numeric_cols) if numeric_cols else '""'
        
        return f"""\
import pandas as pd
import numpy as np
import math
from analytics.schema_manager import ColumnSchemaManager

df = pd.read_csv(r"knowledge_bases/Data/ModelData.csv")

# Clean numeric columns dynamically based on schema
df = ColumnSchemaManager.normalize_column_names(df)
df = ColumnSchemaManager.clean_numeric_columns(df)
"""
    except Exception:
        # Fallback to basic loading if schema generation fails
        return """\
import pandas as pd
import numpy as np
import math

df = pd.read_csv(r"knowledge_bases/Data/ModelData.csv")

# Normalize and clean columns
df.rename(columns={"Scenario Spend": "Scenario Spends"}, inplace=True)
for col in df.select_dtypes(include=['object']).columns:
    if df[col].dtype == 'object':
        try:
            df[col] = df[col].astype(str).str.replace(",", "").astype(float)
        except:
            pass
"""


def _ensure_header(code: str) -> str:
    """
    Guarantee that the mandatory imports and data-loading block are always
    present at the top of every generated script, regardless of whether the
    LLM included them or not.
    """
    if "import pandas as pd" not in code:
        return _get_dynamic_header() + "\n" + code
    return code


def run_code(code: str) -> tuple[str, str]:
    """
    Execute *code* in a subprocess using the current Python interpreter.
    Ensures the mandatory import/data-loading header is always present.
    Returns (stdout, stderr). The subprocess's cwd is the project root so
    relative DATA_PATH references work correctly.
    """
    code = _ensure_header(code)
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".py", delete=False, encoding="utf-8"
    ) as fh:
        fh.write(code)
        tmp = fh.name
    try:
        result = subprocess.run(
            [sys.executable, tmp],
            capture_output=True,
            text=True,
            timeout=CODE_EXEC_TIMEOUT,
            cwd=str(Path.cwd()),
        )
        return result.stdout.strip(), result.stderr.strip()
    except subprocess.TimeoutExpired:
        return "", f"Code execution timed out after {CODE_EXEC_TIMEOUT} seconds."
    finally:
        Path(tmp).unlink(missing_ok=True)
