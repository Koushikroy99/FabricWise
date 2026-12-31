from pydantic import Field

from .common import Resource


class GPU(Resource):
    node_id: str
    vendor: str
    model: str
    architecture: str | None = None
    memory_bytes: int | None = Field(default=None, ge=0, strict=True)
    compute_capability: str | None = None
