from __future__ import annotations

import pandas as pd

import analytics.function as mmm_functions
from analytics.metadata import refresh_dataset_metadata
from analytics.schema_manager import ColumnSchemaManager
# from config import DATA_PATH
from marketing_mix_agent.config import DATA_PATH

# Loaded once at startup; shared across all modules.
df: pd.DataFrame = mmm_functions.load_mmx_data(str(DATA_PATH))

# Generate dynamic metadata from the loaded data
_metadata = refresh_dataset_metadata(df)


def dim_values() -> dict:
    """
    Return unique values for dimension columns (automatically detected).
    Supports any categorical columns like Segments, Channels, etc.
    """
    dim_cols = ColumnSchemaManager.get_dimension_columns(df)
    dimensions = {}
    
    for col in dim_cols:
        unique_vals = sorted(df[col].dropna().unique().tolist())
        dimensions[col.lower()] = unique_vals
    
    # Fallback for backward compatibility: ensure "segments" and "channels" keys exist
    if "segments" not in dimensions and "Segments" in df.columns:
        dimensions["segments"] = sorted(df["Segments"].dropna().unique().tolist())
    if "channels" not in dimensions and "Channels" in df.columns:
        dimensions["channels"] = sorted(df["Channels"].dropna().unique().tolist())
    
    return dimensions


def get_metadata() -> dict:
    """Return the cached metadata for the current dataset."""
    return _metadata


def get_channels() -> list:
    """Get valid channel list from current dataframe."""
    return mmm_functions.get_channels(df)


def get_segments() -> list:
    """Get valid segment list from current dataframe."""
    return mmm_functions.get_segments(df)


def get_valid_dimensions() -> dict:
    """Get all valid dimension values."""
    return mmm_functions.get_valid_dimensions(df)
