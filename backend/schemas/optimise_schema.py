from pydantic import BaseModel, Field
from typing import Dict, Optional


class OptimiseRequest(BaseModel):
    user_id: str
    model_id: str
    model_name: Optional[str] = None

    # Optional: specify which training task to optimize (defaults to <model_id>_v1)
    source_task_id: Optional[str] = None

    # Optional: override optimization config
    optimization_config: Optional[Dict] = None
    optimization: Optional[Dict] = None
