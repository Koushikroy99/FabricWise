from typing import Literal

from pydantic import Field, field_validator

from .common import Resource


class FailureDomain(Resource):
    """Explicit correlated failure group; membership is not inferred from geography."""

    kind: Literal["rack", "switch", "network_adapter", "power", "fabric", "other"]
    member_ids: list[str] = Field(min_length=1)

    @field_validator("member_ids")
    @classmethod
    def unique_members(cls, values: list[str]) -> list[str]:
        if len(values) != len(set(values)):
            raise ValueError("Duplicate failure-domain member IDs")
        return values
