from __future__ import annotations

import os
import json
import logging
import traceback
from pathlib import Path
from typing import Any, Dict, Iterable
import pandas as pd
import boto3
import io

from kedro.framework.session import KedroSession
from kedro.framework.startup import bootstrap_project
from kedro.io import DataCatalog, MemoryDataset
import sys
from kedro.runner import SequentialRunner
from kedro.pipeline import Pipeline
from kedro_datasets.json import JSONDataset
from kedro_datasets.pandas import CSVDataset, ParquetDataset


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except Exception:
        return default


def _safe_float(value: Any, default: float) -> float:
    try:
        return float(value)
    except Exception:
        return default


def _normalize_method(method: str) -> str:
    m = (method or "").strip().lower()
    if m in {"neg exp", "negexp", "negative exponential"}:
        return "negexp"
    if m in {"log", "ln"}:
        return "log"
    return "negexp"


def _build_channel_params(payload: dict) -> dict:
    channels: Iterable[str] = payload.get("channelColumns") or payload.get("selectedChannels") or []
    channel_configs = payload.get("channelConfigs") or {}

    bulk_transformation = payload.get("bulkTransformation")
    bulk_adstock_months = payload.get("bulkAdstockMonths")
    bulk_decay_min = payload.get("bulkDecayMin")
    bulk_decay_max = payload.get("bulkDecayMax")
    bulk_curv_min = payload.get("bulkCurvatureMin")
    bulk_curv_max = payload.get("bulkCurvatureMax")

    adstock_lambda = {}
    adstock_months = {}
    saturation = {
        "default": {
            "method": _normalize_method(bulk_transformation),
            "c": _safe_float(((bulk_curv_min or 0.4) + (bulk_curv_max or 0.7)) / 2, 0.5),
        }
    }

    for ch in channels:
        cfg = channel_configs.get(ch, {})
        decay_min = _safe_float(cfg.get("decayMin", bulk_decay_min), 0.2)
        decay_max = _safe_float(cfg.get("decayMax", bulk_decay_max), 0.5)
        curvature_min = _safe_float(cfg.get("curvatureMin", bulk_curv_min), 0.4)
        curvature_max = _safe_float(cfg.get("curvatureMax", bulk_curv_max), 0.7)

        lam = (decay_min + decay_max) / 2 if decay_min is not None and decay_max is not None else 0.3
        adstock_lambda[ch] = float(lam)

        months = _safe_int(cfg.get("adstockMonths", bulk_adstock_months), 3)
        adstock_months[ch] = months

        saturation[ch] = {
            "method": _normalize_method(cfg.get("transformation", bulk_transformation)),
            "c": float((curvature_min + curvature_max) / 2),
        }

    return {
        "adstock_lambda": adstock_lambda,
        "adstock_months": adstock_months,
        "saturation": saturation,
    }


def build_kedro_params(payload: dict) -> dict:
    # ---------------------------
    # Dynamic column mapping
    # ---------------------------
    selected_channels = payload.get("channelColumns") or payload.get("selectedChannels") or []
    selected_channels = [str(c).strip() for c in selected_channels if str(c).strip()]

    selected_dependents = payload.get("selectedDependents") or []
    selected_controls = payload.get("controlColumns") or payload.get("selectedControls") or []
    selected_controls = [str(c).strip() for c in selected_controls if str(c).strip()]
    # selected_segments = payload.get("selectedSegments") or []
    selected_modeling_approach = payload.get("modelingApproach")
    selected_modeling_approach = selected_modeling_approach if selected_modeling_approach else "by_segment"

    raw_selected_segments = payload.get("selectedSegments")
    if isinstance(raw_selected_segments, list):
        selected_segments = [str(s).strip() for s in raw_selected_segments if str(s).strip()]
    else:
        selected_segments = []

    sales_lag = _safe_int(payload.get("salesLag"), 3)

    # Explicit column names if provided
    id_source_col = payload.get("idColumn") or "HCP_ID"
    month_source_col = payload.get("monthColumn") or "Month"
    target_source_col = payload.get("targetColumn")
    segment_source_col = payload.get("segmentColumn")
    if isinstance(segment_source_col, str):
        segment_source_col = segment_source_col.strip() or None

    # Fallback target mapping from selectedDependents
    if not target_source_col:
        dependent_map = {
            "sales": "Sales",
            "target": "Sales",
        }
        if selected_dependents:
            dep = str(selected_dependents[0])
            target_source_col = dependent_map.get(dep, dep)
        else:
            target_source_col = "Sales"

    # Caller-provided mapping (standard_name -> source_column)
    column_mapping = payload.get("columnMapping") or {}
    # column_mapping = {str(k): v for k, v in column_mapping.items() if k and v}
    column_mapping = {
        str(k): (str(v).strip() if isinstance(v, str) else v)
        for k, v in column_mapping.items()
        if k
    }
    if not segment_source_col:
        column_mapping["segment"] = None

    # Normalize standard names for Kedro downstream
    standard_map = {}
    if id_source_col:
        standard_map["customer_id"] = id_source_col
    if month_source_col:
        standard_map["month"] = month_source_col
    if target_source_col:
        standard_map["target"] = target_source_col
    if segment_source_col:
        standard_map["segment"] = segment_source_col

    # Allow request mapping to override defaults
    # standard_map.update(column_mapping)
    standard_map.update({k: v for k, v in column_mapping.items() if v})

    # After data engineering, columns are normalized to standard names.
    target_col = "target"
    segment_col = "segment" if ("segment" in standard_map and standard_map.get("segment")) else None
    # if not (selected_segments or segment_col):
    #     raise ValueError(
    #         "Segmentation is required by current modeling pipeline. "
    #         "Provide `segmentColumn` (or `columnMapping.segment`) or `selectedSegments`."
    #     )
    segment_param = selected_segments[0] if selected_segments else segment_col
    # OLS path requires segment interaction columns in current Kedro code.
    # If segmentation is not provided, fallback to LME so the run can still proceed.
    # model_type = "ols" if segment_param else "lme"
    model_type = "ols"

    channel_params = _build_channel_params(payload)
    print(f"Built channel params: {channel_params}")
    model_features = [f"{ch}_sat" for ch in selected_channels] + list(selected_controls)
    if sales_lag > 0:
        model_features += [f"{target_col}_lag_{i}" for i in range(1, sales_lag + 1)]

    promo_cost = payload.get("promo_cost_assumptions") or payload.get("channelCostPerUnit") or {}
    reach_assumptions = payload.get("reach_assumptions") or {}

    
    print("optimization_config:", payload.get("optimization_config"))
    optimization_cfg_in = payload.get("optimization_config") or payload.get("optimization") or {}

    # Simple segment level handling: use payload value if valid, else default
    segment_level_override = (
        payload.get("segment_value")
        or payload.get("segmentValue")
        or payload.get("segment_level")
        or payload.get("segmentLevel")
    )
    allowed_levels = {"High", "Medium", "Low"}
    if segment_param:
        if segment_level_override in allowed_levels:
            segment_level = segment_level_override
        elif optimization_cfg_in.get("segment_level") in allowed_levels:
            segment_level = optimization_cfg_in.get("segment_level")
        else:
            segment_level = "High"
        segment_variable = optimization_cfg_in.get("segment_variable") or "segment"
    else:
        segment_level = None
        segment_variable = None

    return {
        "channel_columns": list(selected_channels),
        "feature_engineering": {
            "create_features": {
                "adstock_lambda": channel_params["adstock_lambda"],
                "adstock_months": channel_params["adstock_months"],
                "saturation": channel_params["saturation"],
                "sales_lag_months": sales_lag,
                "horizon": _safe_int(payload.get("horizon"), 12),
                "target_col": target_col,
                "month_column": "month",
                "id_column": "customer_id",
            }
        },
        "roi": {
            "promo_cost_assumptions": promo_cost,
            "channel_columns": list(selected_channels),
        },
        # "optimization": {
        #     "optimization_config": optimization_cfg,
        # },
        "modeling": {
            "common": {
                "target_col": target_col,
                "id_column": "customer_id",
                "month_column": "month",
                "sales_lag_months": sales_lag,
                "model_start_date": None,
            },
            "model_selection": {
                # "model_type": "ols",
                "model_type": model_type,
                "modeling_approach": selected_modeling_approach
            },
            "training": {
                "model_features": model_features,
            },
            "train_lme_model": {
                "fit_method": "lbfgs",
                "reml": True,
                "maxiter": 200,
            },
            "response_curve": {
                "points": 25,
                "max_multiplier": 2.0,
                "step": None,
            },
            "generate_lmm_results": {
                # "segment_column": selected_segments[0] if selected_segments else segment_col,
                "segment_column": segment_param,
                "promo_cost_assumptions": promo_cost,
                "reach_assumptions": reach_assumptions,
            },
        },
        "data_engineering": {
            "prepare_model_input_data": {
                "column_mapping": standard_map,
                "non_channel_columns": [
                    "customer_id",
                    "segment",
                    "month",
                    "target",
                    *selected_controls,
                ],
            }
        },
        "optimization": {
            "optimization_config": {
                "segment_variable": 'segment',#segment_variable, # for the selected segment or default
                "segment_level": None,#segment_level, # for the selected segment value
                "solver":{
                    "method": "COBYLA",
                    "maxiter": 2000,
                    "tol": 0.000001,
                    "catol": 0.000001,
                    "rhobeg": 50.0,
                    "disp": False
                },
                "budget":{
                    "enforce_total": False,
                    "enforcement_mode": "band",
                    "total_budget_spend": 10000, #2396362.7
                    "tolerance": 0.001

                },
                "channel_bounds":{
                    "default":{
                        "min_multiplier": 0.5,
                        "max_multiplier": 1.5
                    },
                    "overall": {
                        # Calls:
                        #   min_budget: 20000
                        #   max_budget: 120000
                        # Email:
                        #   min_budget: 10000
                        #   max_budget: 80000
                        # Virtual_calls:
                        #   min_budget: 10000
                        #   max_budget: 90000
                        # Webinars:
                        #   min_budget: 10000
                        #   max_budget: 80000
                        # Digital_impressions:
                        #   min_budget: 10000
                        #   max_budget: 80000
                    },
                    "per_segment": {
                    },
                },
            },
        },
    }

def get_nested_dict(d: dict, keys: list[str]) -> Any:
    """Safely get nested dict value."""
    current = d
    for key in keys:
        if isinstance(current, dict) and key in current:
            current = current[key]
        else:
            return {}
    return current


def run_kedro_training(
    payload: dict,
    project_path: str,
    run_output_dir: str,  # NEW: S3 prefix like "model_runs/Model_ed8dce70/"
) -> Dict[str, Any]:
    """Run Kedro pipeline with S3 input/output datasets."""
    if not project_path:
        raise ValueError("Kedro project path is not configured")

    project_path = str(Path(project_path).resolve())
    if not os.path.exists(project_path):
        raise FileNotFoundError(f"Kedro project path not found: {project_path}")

    # ✅ S3 paths - no local temp dir needed
    s3_base_path = run_output_dir
    s3_input_path = payload['input_file_path']

    print(f"[KEDRO] Input File Path: {s3_input_path}")
    print(f"[KEDRO] Output base: {s3_base_path}")

    bootstrap_project(project_path)
    src_path = os.path.join(project_path, "src")
    if src_path not in sys.path:
        sys.path.insert(0, src_path)
    extra_params = build_kedro_params(payload)

    # Log resolved params (to stdout + S3)
    print("[KEDRO] Resolved params:", json.dumps(extra_params, indent=2, default=str), flush=True)
    try:
        params_dump_s3 = f"{s3_base_path}kedro_params_resolved.json"
        # JSONDataset(filepath=params_dump_s3)
        print(f"[KEDRO] Params logged to: {params_dump_s3}")
    except Exception as e:
        print(f"[KEDRO] Params logging skipped: {e}")

    # Build runtime catalog
    session = KedroSession.create(project_path=project_path)
    base_context = session.load_context()
    base_catalog = base_context.catalog

    def _flatten_params(d: dict, prefix: str = "") -> list[tuple[str, Any]]:
        items: list[tuple[str, Any]] = []
        for k, v in d.items():
            key = f"{prefix}.{k}" if prefix else str(k)
            if isinstance(v, dict):
                items.extend(_flatten_params(v, key))
            else:
                items.append((key, v))
        return items

    overrides: Dict[str, Any] = {}
    group_paths = set()
    for path, value in _flatten_params(extra_params):
        overrides[f"params:{path}"] = MemoryDataset(value)
        if "." in path:
            group_paths.add(path.rsplit(".", 1)[0])

    # Ensure group-level params datasets exist (unchanged)
    for group in group_paths:
        key = f"params:{group}"
        if key in overrides:
            continue
        current = extra_params
        for part in group.split("."):
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                current = {}
                break
        overrides[key] = MemoryDataset(current)

    # Top-level groups (unchanged)
    for top in extra_params.keys():
        key = f"params:{top}"
        if key not in overrides:
            overrides[key] = MemoryDataset(extra_params[top])

    # Explicitly ensure required group params are present
    try:
        overrides["params:data_engineering.prepare_model_input_data"] = MemoryDataset(
            extra_params["data_engineering"]["prepare_model_input_data"]
        )
    except Exception:
        pass
    try:
        overrides["params:feature_engineering.create_features.saturation"] = MemoryDataset(
            extra_params["feature_engineering"]["create_features"]["saturation"]
        )
    except Exception:
        pass
    try:
        overrides["params:modeling.generate_lmm_results.promo_cost_assumptions"] = MemoryDataset(
            extra_params["modeling"]["generate_lmm_results"]["promo_cost_assumptions"]
        )
    except Exception:
        pass
    try:
        overrides["params:modeling.generate_lmm_results.reach_assumptions"] = MemoryDataset(
            extra_params["modeling"]["generate_lmm_results"]["reach_assumptions"]
        )
    except Exception:
        pass
    try:
        overrides["params:optimization.optimization_config"] = MemoryDataset(
            extra_params["optimization"]["optimization_config"]
        )
    except Exception:
        pass

    raw_df = None
    try:
        # raw_df = pd.read_csv(s3_input_path)
        s3 = boto3.client("s3", region_name="us-east-1")
        bucket_name, key = s3_input_path.replace("s3://", "").split("/", 1)
        obj = s3.get_object(Bucket=bucket_name, Key=key)
        raw_df = pd.read_csv(io.BytesIO(obj["Body"].read()))
        print(raw_df.head())
        # raw_df.rename(columns={"npi": "customer_id", "month": "Month"}, inplace=True)

        month_source_col = (
            payload.get("monthColumn")
            or (payload.get("columnMapping") or {}).get("month")
            or "Month"
        )
        if month_source_col in raw_df.columns:
            sample = raw_df[month_source_col].astype(str).dropna().head(20)
            if sample.str.match(r"^\d{2}-\d{2}$").all():
                raw_df[month_source_col] = pd.to_datetime(
                    raw_df[month_source_col], format="%m-%y", errors="coerce"
                )

    except Exception:
        raw_df = None

    # ✅ S3 DATASETS - Input + All Outputs
    if raw_df is not None:
        overrides["raw_sales_data"] = MemoryDataset(raw_df)
    else:
        overrides["raw_sales_data"] = CSVDataset(filepath=s3_input_path)

    overrides.update({
        # Input
        # "raw_sales_data": CSVDataset(filepath=s3_input_path),

        # Outputs - ALL to S3
        "clean_mmm_data": ParquetDataset(filepath=f"{s3_base_path}clean_mmm_data.parquet"),
        "feature_mmm_data": ParquetDataset(filepath=f"{s3_base_path}feature_mmm_data.parquet"),
        "modeling_data": ParquetDataset(filepath=f"{s3_base_path}modeling_data.parquet"),
        "model_results_json": JSONDataset(filepath=f"{s3_base_path}model_results.json"),
        "response_curve": ParquetDataset(filepath=f"{s3_base_path}response_curve.parquet"),
        "performance": CSVDataset(filepath=f"{s3_base_path}performance.csv"),
        "final_coefficients": CSVDataset(filepath=f"{s3_base_path}final_coefficients.csv"),
        "lt_coefficients": CSVDataset(filepath=f"{s3_base_path}lt_coefficients.csv"),
        "models_meta": CSVDataset(filepath=f"{s3_base_path}models_meta.csv"),
        "feature_df": CSVDataset(filepath=f"{s3_base_path}feature_df.csv"),
        "channel_response_meta": JSONDataset(filepath=f"{s3_base_path}channel_response_meta.json"),
        "corrf_dict": JSONDataset(filepath=f"{s3_base_path}corrf_dict.json"),
        "modeling_impact_summary": CSVDataset(filepath=f"{s3_base_path}modeling_impact_summary.csv"),
        "modeling_impact_hcp_week": CSVDataset(filepath=f"{s3_base_path}modeling_impact_hcp_week.csv"),
        "saturation_alpha": JSONDataset(filepath=f"{s3_base_path}saturation_alpha.json"),
        "saturation_method": JSONDataset(filepath=f"{s3_base_path}saturation_method.json"),
        # optimization outputs
        # "optimized_budget": CSVDataset(filepath=f"{s3_base_path}optimized_budget.csv"),
        # "budget_comparison": CSVDataset(filepath=f"{s3_base_path}budget_comparison.csv"),
        #--------------
        "impact_summary": CSVDataset(filepath=f"{s3_base_path}impact_summary.csv"),
        "impact_hcp_week": CSVDataset(filepath=f"{s3_base_path}impact_hcp_week.csv"),

    })

    # Memory datasets for intermediate results (unchanged)
    for name in ["feature_df", "channel_response_meta", "corrf_dict", "saturation_alpha", "model"]:
        if name not in base_catalog and name not in overrides:
            overrides[name] = MemoryDataset()

    base_data_sets = getattr(base_catalog, "_data_sets", {})
    merged = dict(base_data_sets)
    merged.update(overrides)
    runtime_catalog = DataCatalog(merged)

    # Build a custom context to use runtime catalog
    # Inject runtime catalog into the existing session context
    base_context._catalog = runtime_catalog
    session._context = base_context

    # Run a single combined pipeline (KedroSession allows one run per session)
    from mmx_tool.pipeline_registry import register_pipelines
    pipelines = register_pipelines()
    pipeline = (
        pipelines["data_engineering"]
        + pipelines["feature_engineering"]
        + pipelines["modeling"]
        + pipelines["impact_calculations"]
    )
    # Stop within modeling pipeline (before any external optimization pipeline use).
    # Kedro branches may rename the terminal modeling node, so choose the first available.
    cutoff_candidates = [
        #if you want to cutoff at a specific node, add it here. Otherwise, it will run the full pipeline.
        "calculate_impact_after_modeling",
    ]

    available_node_names = {getattr(node, "name", "") for node in pipeline.nodes}
    cutoff_nodes = [name for name in cutoff_candidates if name in available_node_names]
    if cutoff_nodes:
        pipeline = pipeline.filter(to_nodes=cutoff_nodes)
    runner = SequentialRunner()
    outputs = runner.run(pipeline, runtime_catalog)

    return outputs


def run_kedro_optimization(
    payload: dict,
    project_path: str,
    input_dir: str,
    run_output_dir: str,
) -> Dict[str, Any]:
    """Run only the optimization pipeline using outputs from a prior training task."""
    if not project_path:
        raise ValueError("Kedro project path is not configured")

    project_path = str(Path(project_path).resolve())
    if not os.path.exists(project_path):
        raise FileNotFoundError(f"Kedro project path not found: {project_path}")

    bootstrap_project(project_path)
    src_path = os.path.join(project_path, "src")
    if src_path not in sys.path:
        sys.path.insert(0, src_path)

    extra_params = build_kedro_params(payload)

    # Preflight: ensure required training artifacts exist in input_dir
    try:
        s3 = boto3.client("s3", region_name="us-east-1")
        bucket, key_prefix = input_dir.replace("s3://", "").split("/", 1)
        required_files = [
            "feature_df.csv",
            "lt_coefficients.csv",
            "corrf_dict.json",
            "channel_response_meta.json",
            "saturation_alpha.json",
            "saturation_method.json",
            "models_meta.csv",
        ]
        missing = []
        for fname in required_files:
            key = f"{key_prefix}{fname}"
            try:
                s3.head_object(Bucket=bucket, Key=key)
            except Exception:
                missing.append(fname)
        if missing:
            raise FileNotFoundError(
                f"Missing optimization inputs in {input_dir}: {missing}"
            )
    except Exception as e:
        print(f"[KEDRO][optimization] Preflight failed: {e}", flush=True)
        raise

    # Build runtime catalog
    session = KedroSession.create(project_path=project_path)
    base_context = session.load_context()
    base_catalog = base_context.catalog

    def _flatten_params(d: dict, prefix: str = "") -> list[tuple[str, Any]]:
        items: list[tuple[str, Any]] = []
        for k, v in d.items():
            key = f"{prefix}.{k}" if prefix else str(k)
            if isinstance(v, dict):
                items.extend(_flatten_params(v, key))
            else:
                items.append((key, v))
        return items

    overrides: Dict[str, Any] = {}
    group_paths = set()
    for path, value in _flatten_params(extra_params):
        overrides[f"params:{path}"] = MemoryDataset(value)
        if "." in path:
            group_paths.add(path.rsplit(".", 1)[0])

    for group in group_paths:
        key = f"params:{group}"
        if key in overrides:
            continue
        current = extra_params
        for part in group.split("."):
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                current = {}
                break
        overrides[key] = MemoryDataset(current)

    for top in extra_params.keys():
        key = f"params:{top}"
        if key not in overrides:
            overrides[key] = MemoryDataset(extra_params[top])

    # Explicitly ensure required group params are present
    try:
        overrides["params:optimization.optimization_config"] = MemoryDataset(
            extra_params["optimization"]["optimization_config"]
        )
    except Exception:
        pass

    # Inputs from prior training outputs
    overrides.update({
        "feature_df": CSVDataset(filepath=f"{input_dir}feature_df.csv"),
        "lt_coefficients": CSVDataset(filepath=f"{input_dir}lt_coefficients.csv"),
        "corrf_dict": JSONDataset(filepath=f"{input_dir}corrf_dict.json"),
        "channel_response_meta": JSONDataset(filepath=f"{input_dir}channel_response_meta.json"),
        "saturation_alpha": JSONDataset(filepath=f"{input_dir}saturation_alpha.json"),
        "saturation_method": JSONDataset(filepath=f"{input_dir}saturation_method.json"),
        "models_meta": CSVDataset(filepath=f"{input_dir}models_meta.csv"),
    })

    # Outputs to optimization folder
    overrides.update({
        "optimized_budget": CSVDataset(filepath=f"{run_output_dir}optimized_budget.csv"),
        "budget_comparison": CSVDataset(filepath=f"{run_output_dir}budget_comparison.csv"),
    })

    base_data_sets = getattr(base_catalog, "_data_sets", {})
    merged = dict(base_data_sets)
    merged.update(overrides)
    runtime_catalog = DataCatalog(merged)

    base_context._catalog = runtime_catalog
    session._context = base_context

    from mmx_tool.pipeline_registry import register_pipelines
    pipelines = register_pipelines()
    pipeline = pipelines["optimization"]

    runner = SequentialRunner()
    outputs = runner.run(pipeline, runtime_catalog)

    return outputs
