from pydantic import BaseModel, Field


class GenerationResponse(BaseModel):
    uuid: str
    message: str

class StatusResponse(BaseModel):
    uuid: str = Field(
        ...,
        title="Уникальный идентификатор запроса",
        json_schema_extra={"example": "2389df-23d0fd-s123d3-c1323d"}
        )
    status: str = Field(
        ...,
        title="Статус запроса",
        json_schema_extra={"example": "completed"},
    )
