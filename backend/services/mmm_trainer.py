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

class MMMTrainer:

    def __init__(self, payload):
        self.payload = payload
        self.db = SessionLocal()
        self.model_id = payload["model_id"]
        self.task_id = payload["task_id"]
        self.user_id = payload["user_id"]
        self.input_file_path = payload["input_file_path"]

    @staticmethod
    def build_variant_payloads(raw_payload: dict) -> list[dict]:
        def _intervals(min_val: float, max_val: float) -> list[float]:
            step = (max_val - min_val) / 3.0
            return [min_val + step * i for i in range(4)]

        import copy
        base_payload = copy.deepcopy(raw_payload)
        decay_vals = _intervals(base_payload.get("bulkDecayMin", 0.0), base_payload.get("bulkDecayMax", 0.0))
        curv_vals = _intervals(base_payload.get("bulkCurvatureMin", 0.0), base_payload.get("bulkCurvatureMax", 0.0))

        variants: list[dict] = []
        for idx, (decay_v, curv_v) in enumerate(zip(decay_vals, curv_vals), start=1):
            task_id = f"{base_payload['model_id']}_v{idx}"
            payload = copy.deepcopy(base_payload)
            payload["task_id"] = task_id

            # Apply per-channel overrides
            channel_cfgs = payload.get("channelConfigs") or {}
            for _, cfg in channel_cfgs.items():
                cfg["decayMin"] = float(decay_v)
                cfg["decayMax"] = float(decay_v)
                cfg["curvatureMin"] = float(curv_v)
                cfg["curvatureMax"] = float(curv_v)

            # Apply bulk defaults (if used by any channels)
            payload["bulkDecayMin"] = float(decay_v)
            payload["bulkDecayMax"] = float(decay_v)
            payload["bulkCurvatureMin"] = float(curv_v)
            payload["bulkCurvatureMax"] = float(curv_v)

            variants.append(payload)

        return variants

    def run(self):
        try:
            print(f"[MMMTrainer] Starting model_id={self.model_id} task_id={self.task_id}", flush=True)
            self._update_status("RUNNING")

            result = self._train()

            self._update_success(result)
            print(f"[MMMTrainer] Completed task_id={self.task_id}", flush=True)
            return result

        except Exception as e:
            print(f"[MMMTrainer] Failed task_id={self.task_id} error={e}", flush=True)
            self.db.rollback()
            self._update_failure(str(e))
            raise

        finally:
            self.db.close()

    def _train(self):
        model_task = self.db.query(JobTaskHistory).filter(
            JobTaskHistory.id == self.model_id,
            JobTaskHistory.task_id == self.task_id
        ).first()

        if not model_task:
            raise Exception("Model task run not found")

        # run_base = os.path.dirname(os.path.dirname(self.input_file_path))
        run_base = f"s3://{S3_CONFIG['bucket']}/{S3_CONFIG['user_data']}{self.model_id}/"
        # run_output_dir = os.path.join(run_base, "kedro_outputs", self.task_id)
        run_output_dir = f"{run_base}kedro_outputs/{self.task_id}/"


        print(f"[MMMTrainer] Running Kedro for task_id={self.task_id}", flush=True)
        outputs = run_kedro_training(
            payload=self.payload,
            project_path=CELERY_CONFIG.get("kedro_project_path", ""),
            run_output_dir=run_output_dir,
        )
        print(f"[MMMTrainer] Kedro complete task_id={self.task_id}", flush=True)

        summary = {
            "user_id": self.user_id,
            "model_id": self.model_id,
            "task_id": self.task_id,
            "artifacts_dir": run_output_dir,
        }

        for key in ["performance", "final_coefficients", "response_curve"]:
            if key in outputs:
                summary[key] = self._serialize_value(outputs[key])

        return summary

    def _serialize_value(self, value: Any) -> Any:
        if isinstance(value, AbstractDataset):
            # Prefer filepath attribute if present, otherwise dataset type name
            path = getattr(value, "filepath", None)
            return str(path) if path is not None else value.__class__.__name__
        if isinstance(value, pd.DataFrame):
            return value.to_dict(orient="records")
        if isinstance(value, pd.Series):
            return value.to_dict()
        if hasattr(value, "tolist"):
            return value.tolist()
        return value

    def _update_status(self, status):
        model_task = self.db.query(JobTaskHistory).filter(
            JobTaskHistory.id == self.model_id,
            JobTaskHistory.task_id == self.task_id
        ).first()

        if model_task:
            model_task.task_status = status
            self.db.commit()

    def _update_success(self, result):
        model_task = self.db.query(JobTaskHistory).filter(
            JobTaskHistory.id == self.model_id,
            JobTaskHistory.task_id == self.task_id
        ).first()

        if model_task:
            model_task.task_status = "Success"
            model_task.result_json = result
            self.db.commit()

    def _update_failure(self, error):
        model_task = self.db.query(JobTaskHistory).filter(
            JobTaskHistory.id == self.model_id,
            JobTaskHistory.task_id == self.task_id
        ).first()

        if model_task:
            model_task.task_status = "Failed"
            model_task.result_json = {"error": error}
            self.db.commit()
        print("❌ ERROR OCCURRED SUB RUN")
        print(str(error))
