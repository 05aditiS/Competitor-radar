from datetime import datetime

from pydantic import BaseModel, ConfigDict


class BusinessProfileUpdate(BaseModel):
    company_name: str = ""
    product: str = ""
    customers: str = ""
    price_point: str = ""
    differentiators: str = ""


class BusinessProfileRead(BusinessProfileUpdate):
    model_config = ConfigDict(from_attributes=True)

    updated_at: datetime | None = None
