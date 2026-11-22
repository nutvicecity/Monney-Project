"""Settings loaded from environment variables (see .env.example)."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    line_channel_secret: str
    line_channel_access_token: str
    claude_model: str
    claude_effort: str
    db_path: str
    trial_days: int
    monthly_price_thb: int
    promptpay_id: str
    admin_token: str


def load_settings() -> Settings:
    return Settings(
        line_channel_secret=os.environ.get("LINE_CHANNEL_SECRET", ""),
        line_channel_access_token=os.environ.get("LINE_CHANNEL_ACCESS_TOKEN", ""),
        claude_model=os.environ.get("CLAUDE_MODEL", "claude-opus-5-5"),
        claude_effort=os.environ.get("CLAUDE_EFFORT", "low"),
        db_path=os.environ.get("DB_PATH", "data/bot.db"),
        trial_days=int(os.environ.get("TRIAL_DAYS", "7")),
        monthly_price_thb=int(os.environ.get("MONTHLY_PRICE_THB", "299")),
        promptpay_id=os.environ.get("PROMPTPAY_ID", ""),
        admin_token=os.environ.get("ADMIN_TOKEN", ""),
    )
