from pydantic import BaseModel, Field
from typing import List, Dict

class createNewRunRequest(BaseModel):
    user_id: str
    model_id: str | None = None
    model_name: str | None = None
    payload: Dict[str, dict]
