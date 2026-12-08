from decimal import Decimal
from typing import Optional

from pydantic import BaseModel


class MarketIndexResponse(BaseModel):
    index_code:  str
    name:        str
    description: Optional[str]
    is_active:   bool
    price:       Optional[Decimal]

    model_config = {"from_attributes": True}