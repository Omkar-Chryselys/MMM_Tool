
import os
from typing import Any

import pandas as pd
from kedro.io import AbstractDataset
from database import SessionLocal
from jobhistory import JobHistory, JobTaskHistory
from config import CELERY_CONFIG
from services.kedro_runner import run_kedro_optimization
from config import S3_CONFIG
import re
import boto3
import io

class MMMOptimiser:

    def __init__(self, payload):
        self.payload = payload
        self.db = SessionLocal()
        self.model_id = payload["model_id"]
        self.task_id = payload["task_id"]
        self.source_task_id = payload.get("source_task_id") or self.task_id
        self.user_id = payload["user_id"]
        self.input_file_path = payload["input_file_path"]

   
    def run(self):
        try:
            self._debug_log(f"START task_id={self.task_id} model_id={self.model_id}")
            print(f"[MMMOptimiser] Starting model_id={self.model_id} task_id={self.task_id}", flush=True)
            self._update_status("RUNNING")
            self._debug_log("STATUS=RUNNING")

            result = self._train()

            self._update_success(result)
            self._debug_log("STATUS=SUCCESS")
            print(f"[MMMOptimiser] Completed task_id={self.task_id}", flush=True)
            return result

        except Exception as e:
            print(f"[MMMOptimiser] Failed task_id={self.task_id} error={e}", flush=True)
            self.db.rollback()
            self._update_failure(str(e))
            self._debug_log(f"STATUS=FAILED error={e}")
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
        input_dir = f"{run_base}kedro_outputs/{self.source_task_id}/"
        run_output_dir = f"{run_base}kedro_outputs/{self.task_id}/"

        print(f"[MMMOptimiser] Running Kedro optimization for task_id={self.task_id}", flush=True)
        # print(f"[MMMOptimiser] input_dir={input_dir}", flush=True)
        # print(f"[MMMOptimiser] run_output_dir={run_output_dir}", flush=True)
        # self._debug_log(f"input_dir={input_dir}")
        # self._debug_log(f"run_output_dir={run_output_dir}")
        # # Drop a marker so the output prefix appears in S3 immediately
        # try:
        #     s3 = boto3.client("s3", region_name="us-east-1")
        #     bucket, key_prefix = run_output_dir.replace("s3://", "").split("/", 1)
        #     s3.put_object(
        #         Bucket=bucket,
        #         Key=f"{key_prefix}_STARTED",
        #         Body=b"optimization started"
        #     )
        # except Exception as e:
        #     print(f"[MMMOptimiser] _STARTED marker skipped: {e}", flush=True)
        #     self._debug_log(f"_STARTED marker skipped: {e}")
        outputs = run_kedro_optimization(
            payload=self.payload,
            project_path=CELERY_CONFIG.get("kedro_project_path", ""),
            input_dir=input_dir,
            run_output_dir=run_output_dir,
        )
        print(f"[MMMOptimiser] Kedro optimization complete task_id={self.task_id}", flush=True)

        summary = {
            "user_id": self.user_id,
            "model_id": self.model_id,
            "task_id": self.task_id,
            "artifacts_dir": run_output_dir,
        }

        for key in ["optimized_budget", "budget_comparison", "impact_summary"]:
            if key in outputs:
                summary[key] = self._serialize_value(outputs[key])

        return summary

    def _debug_log(self, message: str):
        try:
            log_path = os.path.join(os.getcwd(), "worker_debug.log")
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(f"[MMMOptimiser] {message}\n")
        except Exception:
            pass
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
