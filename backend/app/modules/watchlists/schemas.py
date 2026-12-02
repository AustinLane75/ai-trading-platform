import uuid

from pydantic import BaseModel, Field, field_validator


class WatchlistOut(BaseModel):
    id: uuid.UUID
    name: str
    symbols: list[str]


class AddSymbol(BaseModel):
    symbol: str = Field(min_length=1, max_length=10)

    @field_validator("symbol")
    @classmethod
    def clean(cls, value: str) -> str:
        value = value.strip().upper()
        if not value.replace(".", "").isalnum():
            raise ValueError("Symbol can only contain letters, numbers and a dot")
        return value
