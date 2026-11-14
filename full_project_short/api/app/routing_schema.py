from typing import Literal

from pydantic import BaseModel, Field


class RouteDecision(BaseModel):
    target: Literal["self", "rag"] = Field(
        description=(
            "Where to handle the user request. "
            "'self': chat / answer directly. "
            "'rag': look it up in the knowledge base of documents."
        )
    )
    # reason: str = Field(description="Short reason for the chosen route.")
