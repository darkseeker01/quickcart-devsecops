from datetime import datetime

from pydantic import BaseModel, ConfigDict


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: str
    event_type: str
    recipient: str
    channel: str
    subject: str
    body: str
    status: str
    created_at: datetime
