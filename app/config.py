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
    business_address: str = ""   # public on the website; payment providers ask for it
    owner_name: str = ""   # the person running the service, shown on the website (payment providers ask for it)
    admin_line_user_id: str = ""
    line_bot_id: str = "@543tmnev"
    # Host names that show the Nutlab homepage at "/" (the caption page then lives at /caption). Seller bot only.
    home_hosts: tuple[str, ...] = ("nutlab.in.th", "www.nutlab.in.th", "home.nutlab.in.th")
    marketing_daily: bool = True
    marketing_hour: int = 8  # Bangkok time
    reminders_daily: bool = True
    reminder_hour: int = 10  # Bangkok time
    # Food ordering (app.food.main): one shop per deployment
    shop_name: str = "ร้านอาหาร"
    liff_id: str = ""                 # LIFF app id, e.g. 1234567890-AbCdEfGh
    line_login_channel_id: str = ""   # LINE Login channel that owns the LIFF app; tokens from other channels are refused
    delivery_fee_thb: int = 30
    allow_cod: bool = True
    food_dev: bool = False            # accept X-Dev-User instead of a LINE token (local demo/tests only)

    @property
    def profile(self) -> Niche:
        return get_niche(self.niche)

    @property
    def omise_enabled(self) -> bool:
        return bool(self.omise_secret_key.startswith("skey_") and self.public_base_url)


def _env(name: str, default: str = "") -> str:
    """Read a variable; blank values and stray quotes (e.g. NAME="" pasted into a host's
    raw editor) fall back to the default instead of becoming an empty setting."""
    value = os.environ.get(name, "").strip().strip('"').strip("'").strip()
    return value or default


def _base_url(value: str) -> str:
    """'example.up.railway.app' -> 'https://example.up.railway.app'. LINE rejects image and
    video URLs without https://, and silently fails the whole reply."""
    value = value.rstrip("/")
    if value and not value.startswith(("https://", "http://")):
        value = "https://" + value
    return value


def _flag(name: str, default: bool) -> bool:
    return _env(name, "true" if default else "false").lower() in ("1", "true", "yes", "on")


def load_settings() -> Settings:
    niche = _env("NICHE", "seller").lower()
    return Settings(
        line_channel_secret=_env("LINE_CHANNEL_SECRET", ""),
        line_channel_access_token=_env("LINE_CHANNEL_ACCESS_TOKEN", ""),
        claude_model=_env("CLAUDE_MODEL", "claude-opus-5-5"),
        claude_effort=_env("CLAUDE_EFFORT", "low"),
        db_path=_env("DB_PATH", "data/bot.db"),
        trial_days=int(_env("TRIAL_DAYS", "7")),
        monthly_price_thb=int(_env("MONTHLY_PRICE_THB", "299")),
        promptpay_id=_env("PROMPTPAY_ID", ""),
        admin_token=_env("ADMIN_TOKEN", ""),
        omise_secret_key=_env("OMISE_SECRET_KEY", ""),
        deepseek_api_key=_env("DEEPSEEK_API_KEY", ""),
        deepseek_model=_env("DEEPSEEK_MODEL", "deepseek-flash"),
        deepseek_vision=_flag("DEEPSEEK_VISION", True),
        deepseek_vision_model=_env("DEEPSEEK_VISION_MODEL", ""),
        anthropic_api_key=_env("ANTHROPIC_API_KEY", ""),
        public_base_url=_base_url(_env("PUBLIC_BASE_URL")),
        niche=niche,
        business_name=_env("BUSINESS_NAME", ""),
        contact_email=_env("CONTACT_EMAIL", ""),
        contact_phone=_env("CONTACT_PHONE", ""),
        business_address=_env("BUSINESS_ADDRESS", ""),
        owner_name=_env("OWNER_NAME", ""),
        admin_line_user_id=_env("ADMIN_LINE_USER_ID", ""),
        # The original bot's ID is only a safe default for that bot; other niches must set it.
        line_bot_id=_env("LINE_BOT_ID", "@543tmnev" if niche == "seller" else ""),
        home_hosts=tuple(_env("HOME_HOSTS", "nutlab.in.th www.nutlab.in.th home.nutlab.in.th").lower().replace(",", " ").split()),
        marketing_daily=_flag("MARKETING_DAILY", True),
        marketing_hour=int(_env("MARKETING_HOUR", "8")),
        reminders_daily=_flag("REMINDERS_DAILY", True),
        reminder_hour=int(_env("REMINDER_HOUR", "10")),
        shop_name=_env("SHOP_NAME", "ร้านอาหาร"),
        liff_id=_env("LIFF_ID", ""),
        line_login_channel_id=_env("LINE_LOGIN_CHANNEL_ID", ""),
        delivery_fee_thb=int(_env("DELIVERY_FEE_THB", "30")),
        allow_cod=_flag("ALLOW_COD", True),
        food_dev=_flag("FOOD_DEV", False),
    )
