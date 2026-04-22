import os
from typing import Any

import pandas as pd
from kedro.io import AbstractDataset
from database import SessionLocal
from jobhistory import JobHistory, JobTaskHistory
from config import CELERY_CONFIG
from services.kedro_runner import run_kedro_training
from config import S3_CONFIG
import re
import boto3
import io

class resultsJsonCreation:

    def __init__(self, payload):
        self.payload = payload
        self.s3path = self.payload["s3path"]
        self.modelingApproach = self.payload["modelingApproach"]

    def build_segment_models_json(self) -> list:

        def parse_s3_uri(uri: str):
            m = re.match(r"s3://([^/]+)/?(.*)", uri)
            if not m:
                raise ValueError(f"Invalid s3 uri: {uri}")
            bucket, key = m.group(1), m.group(2)
            if key and not key.endswith("/"):
                key += "/"
            return bucket, key

        def clean_seg_var(v):
            if pd.isna(v) or v == "" or v is None:
                return None
            m = re.search(r'segment\[(.*?)\]', str(v))
            return m.group(1) if m else str(v)

        def get_feature_name(raw_feature: str, seg_val: str) -> str:
            if seg_val is None:
                return raw_feature
            if "_lag_" in raw_feature:
                return raw_feature.split(":")[0]
            else:
                return raw_feature.split("_")[0]

        try:
            # S3 setup
            s3 = boto3.client("s3", region_name="us-east-1")
            bucket, prefix = parse_s3_uri(self.s3path)

            # Get versions
            paginator = s3.get_paginator("list_objects_v2")
            versions = []

            for page in paginator.paginate(Bucket=bucket, Prefix=prefix, Delimiter="/"):
                for cp in page.get("CommonPrefixes", []):
                    version = cp["Prefix"][len(prefix):].rstrip("/")
                    if version:
                        versions.append(version)

            versions.sort()

            all_segments = []
            global_model_counter = 1

            for version in versions:

                version_prefix = f"{prefix}{version}/"
                coeff_key = version_prefix + "final_coefficients.csv"
                perf_key = version_prefix + "performance.csv"

                # Load coefficients
                coeff_obj = s3.get_object(Bucket=bucket, Key=coeff_key)
                df_coeffs = pd.read_csv(io.BytesIO(coeff_obj["Body"].read()))

                # Load performance
                perf_obj = s3.get_object(Bucket=bucket, Key=perf_key)
                df_perf = pd.read_csv(io.BytesIO(perf_obj["Body"].read()))

                # isSegVarHaveNull = df_coeffs['seg_var'].isnull().sum()
                if self.modelingApproach == "pooled":
                    df_coeffs['seg_var'] = df_coeffs['seg_var'].apply(clean_seg_var)

                    perf_row = df_perf.iloc[0]

                    eval_metrics = {
                        "rSquared": float(perf_row['r2']) if pd.notna(perf_row.get('r2')) else None,
                        "adjustedRSquared": float(perf_row['adj_r2']) if pd.notna(perf_row.get('adj_r2')) else None,
                        "mape": None,
                        "aic": float(perf_row['aic']) if pd.notna(perf_row.get('aic')) else None,
                        "bic": float(perf_row['bic']) if pd.notna(perf_row.get('bic')) else None,
                        "rmse": None,
                        "mae": None,
                    }
                else:
                    df_coeffs['seg_var'] = df_coeffs['segment_levels'].apply(clean_seg_var)
                    df_perf['seg_var'] = df_perf['segment'].apply(clean_seg_var)

                # Identify segments
                unique_segs = sorted([s for s in df_coeffs['seg_var'].unique() if s is not None])

                # Handle No Segment case
                if len(unique_segs) == 0:
                    seg_info = [("seg-no-segment", "No Segment", None)]
                else:
                    seg_info = [(f"seg-segment[{s}]", "Segment", s) for s in unique_segs]

                # Common rows
                common_rows = df_coeffs[df_coeffs['seg_var'].isna()]

                for seg_id, seg_name, seg_val in seg_info:

                    # Build model-specific dataframe
                    if seg_val is None:
                        model_df = df_coeffs.copy()
                        perf_row = df_perf.iloc[0]
                    else:
                        seg_rows = df_coeffs[df_coeffs['seg_var'] == seg_val]
                        model_df = pd.concat([common_rows, seg_rows]).reset_index(drop=True)
                        if self.modelingApproach == "by_segment":
                            perf_row = df_perf[df_perf['seg_var'] == seg_val].reset_index(drop=True)
                            perf_row = perf_row.iloc[0]

                    model_id = f"m{global_model_counter}"
                    global_model_counter += 1

                    # Intercept
                    # if len(unique_segs) == 0:
                    #     intercept_rows = model_df[model_df['feature'].str.lower() == 'intercept']
                    # else:
                    #     intercept_rows = model_df[model_df['feature'].str.lower().str.contains('intercept', na=False)]
                    intercept_rows = model_df[model_df['feature'].str.lower().str.contains('intercept', na=False)]

                    if self.modelingApproach == "by_segment":
                        eval_metrics = {
                            "rSquared": float(perf_row['r2']) if pd.notna(perf_row.get('r2')) else None,
                            "adjustedRSquared": float(perf_row['adj_r2']) if pd.notna(perf_row.get('adj_r2')) else None,
                            "mape": None,
                            "aic": float(perf_row['aic']) if pd.notna(perf_row.get('aic')) else None,
                            "bic": float(perf_row['bic']) if pd.notna(perf_row.get('bic')) else None,
                            "rmse": None,
                            "mae": None,
                        }

                    intercept = {
                        "coefficient": None,
                        "pValue": None,
                        "stdError": None,
                        "p_value": None,
                        "std_err": None
                    }

                    if not intercept_rows.empty:
                        r = intercept_rows.iloc[0]
                        intercept["coefficient"] = float(r['coefficient']) if pd.notna(r.get('coefficient')) else None
                        intercept["p_value"] = float(r['p_value']) if pd.notna(r.get('p_value')) else None
                        intercept["std_err"] = float(r['std_err']) if pd.notna(r.get('std_err')) else None

                    # Coefficients
                    # coef_rows = model_df[model_df['feature'].str.lower() != 'intercept']
                    coef_rows = model_df[~model_df['feature'].str.lower().str.contains('intercept', na=False)]

                    coefficients = []

                    for _, row in coef_rows.iterrows():
                        coefficients.append({
                            "variable": get_feature_name(row['feature'], row['seg_var']),
                            "coefficient": float(row['coefficient']) if pd.notna(row.get('coefficient')) else None,
                            "pValue": float(row['p_value']) if pd.notna(row.get('p_value')) else None,
                            "stdError": float(row['std_err']) if pd.notna(row.get('std_err')) else None,
                            "tStat": None
                        })

                    model = {
                        "modelId": model_id,
                        "coefficients": coefficients,
                        "intercept": intercept,
                        "evaluationMetrics": eval_metrics
                    }

                    all_segments.append({
                        "segmentId": seg_id,
                        "segmentName": seg_name,
                        "segmentValue": seg_val if seg_val else "No Segment",
                        "models": [model]
                    })

            return all_segments
        except Exception as e:
            print("❌ ERROR OCCURRED")
            print(str(e))
