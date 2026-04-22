from __future__ import annotations

import json
import re

import pandas as pd

import analytics.function as mmm_functions
from analytics.data import df


FUNCTION_MAP = {
    "sales_analysis":                 mmm_functions.sales_analysis,
    "spend_analysis":                 mmm_functions.spend_analysis,
    "roi_aggregated":                 mmm_functions.roi_aggregated,
    "mroi_aggregated_weighted":       mmm_functions.mroi_aggregated_weighted,
    "incremental_sales_contribution": mmm_functions.incremental_sales_contribution,
    "total_sales_impact":             mmm_functions.total_sales_impact,
    "investment_recommendation":      mmm_functions.investment_recommendation,
    "top_incremental_drivers":        mmm_functions.top_incremental_drivers,
    "segment_summary":                mmm_functions.segment_summary,
    "segment_channel_details":        mmm_functions.segment_channel_details,
}


def parse_dispatch(text: str) -> list[dict]:
    """
    Extract the dispatch object from the LLM response and return a list of calls.
    Supports both the new {"calls": [...]} format and the legacy {"function": "..."} format.
    Handles markdown code fences and deduplicates identical calls.
    """
    # Strip markdown code fences (```json ... ``` or ``` ... ```)
    text = re.sub(r"```(?:json)?\s*", "", text, flags=re.IGNORECASE).strip()

    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            obj = json.loads(match.group(0))
            # New multi-call format
            if "calls" in obj and isinstance(obj["calls"], list):
                calls = obj["calls"]
                # Deduplicate: keep first occurrence of each unique (function, args) pair
                seen: set[str] = set()
                unique: list[dict] = []
                for call in calls:
                    if not isinstance(call, dict) or "function" not in call:
                        continue
                    key = json.dumps(
                        {"function": call["function"], "args": call.get("args") or {}},
                        sort_keys=True,
                    )
                    if key not in seen:
                        seen.add(key)
                        unique.append(call)
                return unique if unique else [{"function": "unknown", "args": {}}]
            # Legacy single-call format
            if "function" in obj:
                return [{"function": obj["function"], "args": obj.get("args", {})}]
        except json.JSONDecodeError:
            pass
    return [{"function": "unknown", "args": {}}]


def call_function(func_name: str, args: dict) -> object:
    """Invoke the named function from function.py with the given args."""
    fn = FUNCTION_MAP.get(func_name)
    if fn is None:
        raise ValueError(f"No function registered for '{func_name}'")
    # Always pass the pre-loaded DataFrame as the first positional argument
    clean_args = {k: v for k, v in args.items() if v is not None}
    return fn(df, **clean_args)


def format_result(result: object) -> str:
    """Convert a function return value to a readable string for the interpreter."""
    if isinstance(result, pd.DataFrame):
        return result.to_string(index=False)
    if isinstance(result, dict):
        return "\n".join(f"{k}: {v}" for k, v in result.items())
    return str(result)
