from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from ninja import Schema


class CountrySchema(Schema):
    id: UUID
    name: str
    capital: Optional[str] = None
    region: Optional[str] = None
    population: int
    currency_code: Optional[str] = None
    exchange_rate: Optional[Decimal] = None
    estimated_gdp: Optional[Decimal] = None
    flag_url: Optional[str] = None
    last_refreshed_at: datetime


class StatusSchema(Schema):
    total_countries: int
    last_refreshed_at: datetime


class ErrorSchema(Schema):
    error: str
    details: Optional[dict] = None


class MessageSchema(Schema):
    message: str
    countries_processed: int
