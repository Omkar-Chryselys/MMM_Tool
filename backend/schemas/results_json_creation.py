from pydantic import BaseModel
from typing import List


class ResultsJsonCreation(BaseModel):
    model_id: str
    modelingApproach: str
