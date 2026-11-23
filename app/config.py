"""Settings loaded from environment variables (see .env.example)."""

import os
from dataclasses import dataclass

from .niches import Niche, get_niche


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
    omise_secret_key: str = ""
    deepseek_api_key: str = ""
    deepseek_model: str = "deepseek-flash"
    deepseek_vision: bool = True
    deepseek_vision_model: str = ""
    anthropic_api_key: str = ""
    public_base_url: str = ""
    niche: str = "seller"
    business_name: str = ""   # shown on the website as the service provider
    contact_email: str = ""   # public on the website; optional
    contact_phone: str = ""   # public on the website; optional
    admin_line_user_id: str = ""
    line_bot_id: str = "@543tmnev"
    marketing_daily: bool = True
    marketing_hour: int = 8  # Bangkok time
    reminders_daily: bool = True
    reminder_hour: int = 10  # Bangkok time

    @property
    def profile(self) -> Niche:
        return get_niche(self.niche)

    @property
    def omise_enabled(self) -> bool:
        return bool(self.omise_secret_key.startswith("skey_") and self.public_base_url)


def load_settings() -> Settings:
    niche = os.environ.get("NICHE", "seller").strip().lower()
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
        omise_secret_key=os.environ.get("OMISE_SECRET_KEY", "").strip(),
        deepseek_api_key=os.environ.get("DEEPSEEK_API_KEY", ""),
        deepseek_model=os.environ.get("DEEPSEEK_MODEL", "deepseek-flash"),
        deepseek_vision=os.environ.get("DEEPSEEK_VISION", "true").lower() in ("1", "true", "yes"),
        deepseek_vision_model=os.environ.get("DEEPSEEK_VISION_MODEL", ""),
        anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY", ""),
        public_base_url=os.environ.get("PUBLIC_BASE_URL", "").strip().rstrip("/"),
        niche=niche,
        business_name=os.environ.get("BUSINESS_NAME", "").strip(),
        contact_email=os.environ.get("CONTACT_EMAIL", "").strip(),
        contact_phone=os.environ.get("CONTACT_PHONE", "").strip(),
        admin_line_user_id=os.environ.get("ADMIN_LINE_USER_ID", "").strip(),
        # The original bot's ID is only a safe default for that bot; other niches must set it.
        line_bot_id=os.environ.get("LINE_BOT_ID", "@543tmnev" if niche == "seller" else "").strip(),
        marketing_daily=os.environ.get("MARKETING_DAILY", "true").lower() in ("1", "true", "yes"),
        marketing_hour=int(os.environ.get("MARKETING_HOUR", "8")),
        reminders_daily=os.environ.get("REMINDERS_DAILY", "true").lower() in ("1", "true", "yes"),
        reminder_hour=int(os.environ.get("REMINDER_HOUR", "10")),
    )
