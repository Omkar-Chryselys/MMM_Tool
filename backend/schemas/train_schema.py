from pydantic import BaseModel, Field
from typing import List, Dict

# class TrainRequest(BaseModel):
#     user_id: str
#     run_id: str
#     input_file_name: str
#     target: str
#     features: List[str]
#     budget: float

class TrainRequest(BaseModel):
    user_id: str
    model_id: str | None = None
    model_name: str | None = None
    input_file_name: str | None = None

    # Dynamic schema mapping
    idColumn: str | None = None
    monthColumn: str | None = None
    targetColumn: str | None = None
    segmentColumn: str | None = None
    columnMapping: Dict[str, str] | None = None
    channelColumns: List[str] | None = None
    controlColumns: List[str] | None = None

    selectedChannels: List[str] = Field(default_factory=list)
    selectedDependents: List[str] = Field(default_factory=list)
    selectedControls: List[str] = Field(default_factory=list)
    selectedSegments: List[str] | None = Field(default_factory=list)

    salesLag: float | None = None
    salesUnitPrice: float | None = None
    channelCostPerUnit: Dict[str, float] = Field(default_factory=dict)
    channelConfigs: Dict[str, dict] = Field(default_factory=dict)
    segmentChannelConfigs: Dict[str, dict] = Field(default_factory=dict)

    bulkTransformation: str | None = None
    bulkAdstockMonths: float | None = None
    bulkDecayMin: float | None = None
    bulkDecayMax: float | None = None
    bulkCurvatureMin: float | None = None
    bulkCurvatureMax: float | None = None
    configScope: str | None = None

    brand_name: str | None = None
    therapeutic_area: str | None = None
    brand_growth_stage: str | None = None
    selected_dataset_name: str | None = None

    columns: List[str] = Field(default_factory=list)
    numericColumns: List[str] = Field(default_factory=list)
    categoricalColumns: List[str] = Field(default_factory=list)

    segmentValues: Dict[str, List[str]] = Field(default_factory=dict)
    total_rows: float | None = None
    total_columns: float | None = None
    ui_step: str | None = None
    step: float | None = None
    modelingApproach: str | None = None

class TrainResponse(BaseModel):
    task_id: str
