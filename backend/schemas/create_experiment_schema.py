from pydantic import BaseModel, Field
from typing import List, Dict

class createExperimentRequest(BaseModel):
    user_id: str
    model_name: str | None = None
    payload: Dict[str, dict]
