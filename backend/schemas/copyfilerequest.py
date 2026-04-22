from pydantic import BaseModel, Field
from typing import List, Dict
from typing import Optional

class CopyRequest(BaseModel):  # Renamed for clarity
    experimentId: str
    finalname: str
    model_id: Optional[str] = None
