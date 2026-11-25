from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, PlainSerializer


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    user_id: int
    amount: Annotated[Decimal, PlainSerializer(float, return_type=float)]
    currency: str
    status: str
    failure_reason: str | None
    created_at: datetime
