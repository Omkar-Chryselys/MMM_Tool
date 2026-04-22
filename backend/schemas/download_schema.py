from pydantic import BaseModel
from typing import List


class DownloadResultsRequest(BaseModel):
    user_id: str
    base_run_id: str | None = None
    run_ids: List[str] | None = None
    variant_indices: List[int] | None = None
    include: List[str] | None = None
