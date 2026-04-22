import os
import sys

from celery import Celery
from config import CELERY_CONFIG

# Ensure local modules (services, storage, etc.) are importable in the worker
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

celery_app = Celery(
    "worker",
    broker = CELERY_CONFIG["broker_url"],
    backend = CELERY_CONFIG["result_backend"]
)

@celery_app.task(bind=True)
def train_mmm_model(self, payload):
    # Lazy import so Kedro loads only in the worker, not the API process.
    from services.mmm_trainer import MMMTrainer
    return MMMTrainer(payload).run()

@celery_app.task(bind=True)
def optimise_mmm_model(self, payload):
    # Lazy import so Kedro loads only in the worker, not the API process.
    from services.mmm_optimiser import MMMOptimiser
    return MMMOptimiser(payload).run()
