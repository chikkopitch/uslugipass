from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class UserBase(BaseModel):
    telegram_id: int
    username: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None

class UserCreate(UserBase):
    pass

class User(UserBase):
    id: int
    is_subscribed: bool
    subscription_end_date: Optional[datetime] = None
    telegram_subscription_id: Optional[str] = None

    class Config:
        orm_mode = True
