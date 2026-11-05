from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Status = Literal["new", "in_progress", "done"]


class _Strict(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class CategoryCreate(_Strict):
    name: str = Field(min_length=2, max_length=40)


class CategoryRead(CategoryCreate):
    id: int


class SeedCategory(CategoryCreate):
    id: int = Field(gt=0)


class RecordCreate(_Strict):
    code: str = Field(min_length=3, max_length=40)
    title: str = Field(min_length=3, max_length=120)
    category_id: int = Field(gt=0)
    value: float = Field(ge=0, allow_inf_nan=False)
    status: Status


class RecordReplace(RecordCreate):
    """Повна заміна змінюваних полів."""


class RecordRead(RecordCreate):
    """Запис у відповіді."""

    id: int
    category_name: str
