import re
from typing import Literal, Optional, Union
from pydantic import BaseModel, Field, field_validator
TO_COMPLETE = "à compléter"


class Product(BaseModel):
    name: str = Field(description="Product name, exactly as in the input")
    quantity: Optional[Union[int, float, str]] = Field(
        default=None, description="Quantity if stated, else null"
    )

    @field_validator("quantity", mode="before")
    @classmethod
    def quantity_to_str(cls, v):
        return None if v is None else str(v)


class Offer(BaseModel):
    title: str = Field(description="Short offer title built only from the input")
    products: list[Product] = Field(default_factory=list)
    offer_type: Literal["discount_percent", "fixed_price", "bogo", "other", "unknown"] = "unknown"
    discount_percent: Optional[float] = Field(
        default=None, description="Percent off, only if stated in the input"
    )
    price: Optional[float] = Field(
        default=None, description="Price in TND, only if stated in the input"
    )
    start_date: str = Field(
        default=TO_COMPLETE, description="ISO date or 'à compléter'"
    )
    end_date: str = Field(
        default=TO_COMPLETE, description="ISO date or 'à compléter'"
    )
    conditions: list[str] = Field(
        default_factory=list, description="Conditions stated in the input only"
    )
    missing_fields: list[str] = Field(
        default_factory=list, description="Names of fields not found in the input"
    )

    @field_validator("price", "discount_percent", mode="before")
    @classmethod
    def to_number(cls, v):
        if v is None or isinstance(v, (int, float)):
            return v
        match = re.search(r"\d+(?:[.,]\d+)?", str(v))
        return float(match.group().replace(",", ".")) if match else None


class Texts(BaseModel):
    fr: str
    ar: str
    derja: str


class Proposal(BaseModel):
    offer: Offer
    texts: Texts
    warnings: list[str] = Field(
        default_factory=list, description="Misleading wording detected"
    )