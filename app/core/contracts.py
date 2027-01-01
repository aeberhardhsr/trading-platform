from decimal import Decimal
from typing import Literal

from pydantic import AwareDatetime, Field, model_validator

from app.core.domain import Strict


class ModeSelection(Strict):
    mode: Literal["TESTNET", "LIVE"]


class TimezoneSelection(Strict):
    timezone: str = Field(min_length=1, max_length=128, description="IANA-Zeitzone, z. B. Europe/Zurich")


class Intent(Strict):
    intent_id: str
    symbol: str
    side: Literal["BUY", "SELL"]
    order_type: Literal["LIMIT", "STOP_LOSS_LIMIT"]
    quantity: Decimal = Field(gt=0)
    limit_price: Decimal = Field(gt=0)
    max_total_debit: Decimal = Field(ge=0)
    policy_version: str
    allocation_ids: list[str] = Field(min_length=1)
    expires_at: AwareDatetime


class Event(Strict):
    event_id: str
    event_type: str
    schema_version: Literal[1]
    correlation_id: str
    occurred_at: AwareDatetime
    environment: Literal["BACKTEST", "TESTNET", "LIVE"]
    account_id: str
    payload: dict

    @model_validator(mode="after")
    def validate_event(self):
        if not self.account_id.startswith(self.environment.lower() + "-"):
            raise ValueError("Kontokontext")
        if self.event_type == "order.intent.created":
            p = Intent(**self.payload)
            if p.expires_at <= self.occurred_at:
                raise ValueError("Ablauf")
        return self
