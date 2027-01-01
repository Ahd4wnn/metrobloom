from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "development"  # development, test, staging or production
    database_url: str = "postgresql+psycopg://metrobloom@127.0.0.1:5544/metrobloom_dev"
    site_origin: str = "http://localhost:5173"
    secret_key: str = "development-only"
    media_dir: Path = Path("../media")
    sms_provider: str = "console"
    msg91_key: str = ""
    msg91_template: str = ""
    whatsapp_provider: str = "console"
    whatsapp_token: str = ""
    whatsapp_phone_id: str = ""
    razorpay_url: str = "https://api.razorpay.com/v1"  # only the tests change this
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""
    beta_codes: bool = False  # login codes appear on the screen for testers, so anyone who knows a number can open that account
    authenticator: bool = True  # owners and admins also enter a code from their authenticator app
    firebase_key: str = "firebase-key.json"  # the private key file from the Firebase project, for notifications in the app
    push_key: str = ""  # made once with: python -m app.cli create-push-key

    @model_validator(mode="after")
    def safe_in_production(self):
        if self.env == "production":
            if self.beta_codes:
                raise ValueError("BETA_CODES is only for test servers. Turn it off before real customers come.")
            missing = [
                k
                for k in ("msg91_key", "whatsapp_token", "razorpay_key_id", "razorpay_key_secret", "razorpay_webhook_secret", "push_key")
                if not getattr(self, k)
            ]
            if not Path(self.firebase_key).is_file():
                missing.append("firebase_key (the file from Firebase)")
            if missing or len(self.secret_key) < 32 or "console" in (self.sms_provider, self.whatsapp_provider):
                raise ValueError(
                    f"Production needs real keys. Missing: {missing or 'a long SECRET_KEY or a real SMS or WhatsApp provider'}"
                )
        return self


settings = Settings()
