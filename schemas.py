from typing import Literal, Optional

from pydantic import BaseModel, Field


class IncidentIn(BaseModel):
    title: str = Field(min_length=5, max_length=140)
    description: str = Field(min_length=20, max_length=4000)
    service: str = Field(min_length=2, max_length=80)
    environment: Literal["production", "staging", "development"] = "production"


class ResolveIn(BaseModel):
    root_cause: str = Field(min_length=5, max_length=1500)
    resolution: str = Field(min_length=5, max_length=2500)
    outcome: Literal["worked", "partial", "failed"] = "worked"
    minutes_to_resolve: Optional[int] = Field(default=None, ge=0, le=100000)


class ChatIn(BaseModel):
    message: str = Field(min_length=2, max_length=2000)
    incident_id: Optional[str] = Field(default=None, max_length=20)


class SearchIn(BaseModel):
    query: str = Field(min_length=2, max_length=500)
