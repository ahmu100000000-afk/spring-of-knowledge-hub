from pydantic import BaseModel
from typing import Optional

class SystemSettingsBase(BaseModel):
    currency: str = "ETB"
    language: str = "en"

class SystemSettingsUpdate(BaseModel):
    currency: Optional[str] = None
    language: Optional[str] = None

class SystemSettings(SystemSettingsBase):
    id: str
    school_name: str

    class Config:
        from_attributes = True
