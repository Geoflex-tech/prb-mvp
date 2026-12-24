from datetime import datetime, timezone
from typing import Optional
from sqlmodel import SQLModel, Field


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Commodity(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    slug: str = Field(index=True, unique=True)
    name_en: str
    name_local: str = ""
    unit: str = "bag"
    active: bool = True


class Price(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    commodity_id: int = Field(foreign_key="commodity.id", index=True)
    market: str = "Jos Market"
    price_ngn: int
    source: str = "manual"
    updated_at: datetime = Field(default_factory=utcnow)


class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    phone: str = Field(index=True, unique=True)
    language: str = "en"
    community: str = ""
    registered: bool = False
    registered_at: datetime = Field(default_factory=utcnow)


class SMSLog(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    phone: str = Field(index=True)
    direction: str = "out"          # "out" or "in"
    body: str
    language: str = "en"
    status: str = "stub_queued"     # stub_queued, sent, failed, received
    created_at: datetime = Field(default_factory=utcnow)


class ChannelEvent(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    channel: str = Field(index=True)   # ussd | ivr | sms
    phone: str = Field(index=True)
    action: str                        # price_query, weather_query, registration, sms_price_query, ...
    outcome: str = "ok"                # ok | cancelled | invalid | error
    language: str = "en"
    created_at: datetime = Field(default_factory=utcnow)