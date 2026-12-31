from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)
class Resource(StrictModel):
    id: str = Field(min_length=1)
class SnapshotMetadata(Resource):
    generated_at: datetime
