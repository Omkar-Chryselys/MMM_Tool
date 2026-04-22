"""
Dynamic Column Schema Manager

Centralizes all column schema logic to support multiple clients,
datasets, channels, and segments without hardcoding column names.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import pandas as pd

from marketing_mix_agent.config import SCHEMA_CONFIG_PATH


class ColumnSchemaManager:
    """
    Manages dynamic column schema detection and normalization.
    Supports multiple clients and varying dataset structures.
    """

    _instance: Optional[ColumnSchemaManager] = None
    _schema: Optional[dict] = None

    def __new__(cls) -> ColumnSchemaManager:
        """Singleton pattern for schema manager."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    def load_schema(cls, force_reload: bool = False) -> dict:
        """Load schema from config file or from dataframe."""
        if cls._schema is None or force_reload:
            try:
                if SCHEMA_CONFIG_PATH.exists():
                    with open(SCHEMA_CONFIG_PATH, "r") as f:
                        cls._schema = json.load(f)
                else:
                    cls._schema = {"all_columns": [], "string_columns": [], "numeric_columns": []}
            except (json.JSONDecodeError, IOError):
                cls._schema = {"all_columns": [], "string_columns": [], "numeric_columns": []}
        return cls._schema

    @classmethod
    def get_all_columns(cls) -> list[str]:
        """Get all column names from schema."""
        schema = cls.load_schema()
        return schema.get("all_columns", [])

    @classmethod
    def get_numeric_columns(cls) -> list[str]:
        """Get list of numeric columns from schema."""
        schema = cls.load_schema()
        return schema.get("numeric_columns", [])

    @classmethod
    def get_string_columns(cls) -> list[str]:
        """Get list of string/categorical columns from schema."""
        schema = cls.load_schema()
        return schema.get("string_columns", [])

    @classmethod
    def get_dimension_columns(cls, df: Optional[pd.DataFrame] = None) -> list[str]:
        """
        Auto-detect dimension columns (low-cardinality categorical columns).
        Excludes lag columns and other technical columns.
        
        Args:
            df: Optional dataframe to analyze. If provided, auto-detects dimensions.
               If None, uses columns from schema.
        
        Returns:
            List of dimension column names.
        """
        if df is not None:
            # Auto-detect from dataframe
            dimensions = []
            # Columns to skip (lag columns, technical columns)
            skip_patterns = ['lag', 'lag_', '_lag', 'abs', 'impact_%', 'scenario_id', 'model_id']
            
            for col in df.columns:
                # Skip if matches skip pattern
                col_lower = col.lower()
                if any(pattern in col_lower for pattern in skip_patterns):
                    continue
                
                if df[col].dtype == "object":
                    unique_vals = df[col].dropna().unique().tolist()
                    # Include if reasonable number of unique values (not too many, not too few)
                    # Max 50 to avoid including ID-like columns
                    if 1 < len(unique_vals) < 50:
                        dimensions.append(col)
            return dimensions
        
        # Fallback: detect from string columns with low cardinality
        string_cols = cls.get_string_columns()
        return string_cols if string_cols else []

    @classmethod
    def normalize_column_names(cls, df: pd.DataFrame) -> pd.DataFrame:
        """
        Normalize column names in dataframe.
        E.g., "Scenario Spend" -> "Scenario Spends" for consistency.
        """
        rename_map = {
            "Scenario Spend": "Scenario Spends",
        }
        
        # Only rename columns that actually exist
        actual_renames = {k: v for k, v in rename_map.items() if k in df.columns}
        if actual_renames:
            df.rename(columns=actual_renames, inplace=True)
        
        return df

    @classmethod
    def clean_numeric_columns(cls, df: pd.DataFrame, columns: Optional[list[str]] = None) -> pd.DataFrame:
        """
        Clean numeric columns by removing commas and converting to float.
        
        Args:
            df: Dataframe to clean
            columns: Specific columns to clean. If None, cleans all numeric columns from schema.
        
        Returns:
            Cleaned dataframe
        """
        if columns is None:
            columns = cls.get_numeric_columns()
        
        # Also try to clean columns with alternate names (before renaming)
        alternate_names = {
            "Scenario Spend": "Scenario Spends",
            "Scenario Spends": "Scenario Spends",
        }
        
        # Clean columns that exist - try both original and alternate names
        cols_to_clean = set(columns)
        for original, alternate in alternate_names.items():
            if original in df.columns:
                cols_to_clean.add(original)
            if alternate in df.columns:
                cols_to_clean.add(alternate)
        
        for col in cols_to_clean:
            if col in df.columns:
                try:
                    df[col] = df[col].astype(str).str.replace(",", "").astype(float)
                except (ValueError, AttributeError):
                    # Skip if column can't be converted
                    pass
        
        return df

    @classmethod
    def validate_columns_exist(cls, df: pd.DataFrame, required_columns: list[str]) -> bool:
        """
        Validate that required columns exist in dataframe.
        
        Args:
            df: Dataframe to validate
            required_columns: List of column names to check
        
        Returns:
            True if all required columns exist, False otherwise
        """
        missing = [col for col in required_columns if col not in df.columns]
        if missing:
            print(f"⚠️ Missing columns: {missing}")
        return len(missing) == 0

    @classmethod
    def get_metric_columns(
        cls,
        metric: str,
        include_historical: bool = True,
        include_scenario: bool = True
    ) -> dict:
        """
        Get column names for a specific metric (e.g., 'Sales', 'Spends', 'ROI').
        
        Args:
            metric: Metric name (e.g., 'Sales', 'Spends', 'ROI', 'MROI')
            include_historical: Include historical version
            include_scenario: Include scenario version
        
        Returns:
            Dict with 'historical' and/or 'scenario' keys
        """
        result = {}
        
        if include_historical:
            hist_col = f"Historical {metric}"
            result["historical"] = hist_col
        
        if include_scenario:
            # Handle special case: "Spends" may be stored as "Spend" in CSV
            if metric == "Spends":
                scen_col = "Scenario Spend"
            else:
                scen_col = f"Scenario {metric}"
            result["scenario"] = scen_col
        
        return result

    @classmethod
    def update_schema_from_dataframe(cls, df: pd.DataFrame) -> None:
        """Re-generate schema from a loaded dataframe."""
        from schema import build_schema_config
        build_schema_config()
        cls._schema = None  # Clear cache to reload
