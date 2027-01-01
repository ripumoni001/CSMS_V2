from pydantic import BaseModel, Field
from typing import Optional

class LoginIn(BaseModel):
    employee_id: str
    password: str

class UserCreate(BaseModel):
    employee_id: str = Field(min_length=2, max_length=50)
    full_name: str = Field(min_length=2, max_length=150)
    temporary_password: str = Field(min_length=8, max_length=128)
    role: str = "employee"

class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)

class LineIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)

class ProductIn(BaseModel):
    line_id: int
    name: str = Field(min_length=1, max_length=150)

class SKUIn(BaseModel):
    product_id: int
    name: str = Field(min_length=1, max_length=150)

class SampleIn(BaseModel):
    line_id: int
    product_id: int
    sku_id: int
    batch_number: str = Field(min_length=1, max_length=100)
    quantity: float = Field(gt=0)
    unit: str = Field(min_length=1, max_length=30)
    remarks: Optional[str] = None

class UserActiveIn(BaseModel):
    is_active: bool
