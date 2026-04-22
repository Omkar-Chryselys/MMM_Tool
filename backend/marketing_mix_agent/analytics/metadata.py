"""
Dynamic metadata extraction from ModelData.csv.
Automatically detects columns, unique values, and data characteristics
to support adaptive agent prompts across different client datasets.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

# from config import DATA_PATH
from marketing_mix_agent.config import DATA_PATH



class DataMetadata:
    """Extract and manage metadata from the MMM dataset."""
    
    # Cache file path
    CACHE_PATH = Path("knowledge_bases/metadata.json")
    
    @classmethod
    def extract_from_dataframe(cls, df: pd.DataFrame) -> dict:
        """
        Extract comprehensive metadata from the loaded dataframe.
        Returns a dictionary with all schema and data insights.
        """
        metadata = {
            "generated_at": datetime.now().isoformat(),
            "data_source": str(DATA_PATH),
            "row_count": len(df),
            "columns": cls._extract_columns(df),
            "categorical_values": cls._extract_categorical_values(df),
            "numeric_statistics": cls._extract_numeric_stats(df),
            "dimensions": cls._extract_dimensions(df),
        }
        return metadata
    
    @classmethod
    def _extract_columns(cls, df: pd.DataFrame) -> dict:
        """Extract information about each column."""
        columns = {}
        for col in df.columns:
            columns[col] = {
                "data_type": str(df[col].dtype),
                "non_null_count": int(df[col].notna().sum()),
                "null_count": int(df[col].isna().sum()),
            }
        return columns
    
    @classmethod
    def _extract_categorical_values(cls, df: pd.DataFrame) -> dict:
        """Extract unique values for categorical columns like Segments and Channels."""
        categorical = {}
        
        # Auto-detect categorical columns (low cardinality string columns)
        for col in df.columns:
            if df[col].dtype == "object":
                unique_vals = sorted(df[col].dropna().unique().tolist())
                # Include if reasonable number of unique values (not too many, not too few)
                if 1 < len(unique_vals) < 1000:
                    categorical[col] = {
                        "unique_count": len(unique_vals),
                        "values": unique_vals,
                    }
        
        return categorical
    
    @classmethod
    def _extract_numeric_stats(cls, df: pd.DataFrame) -> dict:
        """Extract statistics for numeric columns."""
        numeric_stats = {}
        
        for col in df.select_dtypes(include=["number"]).columns:
            numeric_stats[col] = {
                "min": float(df[col].min()),
                "max": float(df[col].max()),
                "mean": float(df[col].mean()),
                "median": float(df[col].median()),
                "std": float(df[col].std()),
            }
        
        return numeric_stats
    
    @classmethod
    def _extract_dimensions(cls, df: pd.DataFrame) -> dict:
        """
        Extract dimension information from categorical columns.
        Auto-detects dimensions based on column type and cardinality.
        Supports any client-specific dimension columns (Segments, Channels, etc.)
        Excludes lag and technical columns.
        """
        dimensions = {}
        
        # Auto-detect dimension columns (categorical with low cardinality)
        # Skip lag and technical columns
        skip_patterns = ['lag', 'lag_', '_lag', 'abs', 'impact', 'scenario_id', 'model_id']
        
        for col in df.columns:
            col_lower = col.lower()
            # Skip lag and technical columns
            if any(pattern in col_lower for pattern in skip_patterns):
                continue
                
            if df[col].dtype == "object":
                unique_vals = sorted(df[col].dropna().unique().tolist())
                # Include if has 2-50 unique values (reasonable dimension cardinality)
                if 1 < len(unique_vals) < 50:
                    dim_key = col.lower()  # Use lowercase key for consistency
                    dimensions[dim_key] = {
                        "count": len(unique_vals),
                        "values": unique_vals,
                        "column_name": col,  # Store actual column name for reference
                    }
        
        return dimensions
    
    @classmethod
    def save_to_cache(cls, metadata: dict) -> None:
        """Save metadata to JSON cache file."""
        cls.CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(cls.CACHE_PATH, "w") as f:
            json.dump(metadata, f, indent=2)
    
    @classmethod
    def load_from_cache(cls) -> dict | None:
        """Load metadata from cache if it exists."""
        if cls.CACHE_PATH.exists():
            try:
                with open(cls.CACHE_PATH, "r") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return None
        return None
    
    @classmethod
    def get_metadata(cls, df: pd.DataFrame, use_cache: bool = True) -> dict:
        """
        Get metadata, optionally using cache.
        Args:
            df: The dataframe to extract metadata from
            use_cache: If True, save extracted metadata to cache
        Returns:
            Dictionary with complete metadata
        """
        metadata = cls.extract_from_dataframe(df)
        if use_cache:
            cls.save_to_cache(metadata)
        return metadata
    
    @classmethod
    def get_cached_metadata(cls) -> dict | None:
        """Get cached metadata without re-extracting."""
        return cls.load_from_cache()


def refresh_dataset_metadata(df: pd.DataFrame) -> dict:
    """
    Refresh and cache the dataset metadata.
    Call this whenever the dataset is loaded or changed.
    """
    return DataMetadata.get_metadata(df, use_cache=True)


def get_dataset_metadata() -> dict:
    """
    Get current dataset metadata from cache, or empty dict if not available.
    Use this in prompts to reference the live data schema.
    """
    metadata = DataMetadata.get_cached_metadata()
    if metadata is None:
        return {"error": "Metadata not yet generated. Load data first."}
    return metadata
