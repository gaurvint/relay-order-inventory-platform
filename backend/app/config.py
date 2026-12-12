import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    database_url: str = "sqlite:///./data/orders.db"
    billing_database_url: str = "sqlite:///./data/billing.db"
    billing_url: str = "http://127.0.0.1:8001"
    jwt_secret: str = "local-demo-only-change-this-secret-before-deployment"
    billing_service_key: str = "local-billing-demo-key-change-before-deployment"
    demo_mode: bool = True
    retry_base_seconds: int = 5
    max_attempts: int = 5
    lease_seconds: int = 30
    token_minutes: int = 60
    cors_origins: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173")

    @classmethod
    def from_env(cls):
        demo = os.getenv("DEMO_MODE", "true").lower() == "true"
        if not demo:
            for name in ("JWT_SECRET", "BILLING_SERVICE_KEY"):
                value = os.getenv(name, "")
                if len(value) < 32 or "demo" in value.lower() or "change" in value.lower():
                    raise RuntimeError(f"{name} must be a strong non-demo secret (32+ characters)")
        settings = cls(
            database_url=os.getenv("DATABASE_URL", cls.database_url),
            billing_database_url=os.getenv("BILLING_DATABASE_URL", cls.billing_database_url),
            billing_url=os.getenv("BILLING_URL", cls.billing_url),
            jwt_secret=os.getenv("JWT_SECRET", cls.jwt_secret),
            billing_service_key=os.getenv("BILLING_SERVICE_KEY", cls.billing_service_key),
            demo_mode=demo,
            retry_base_seconds=int(os.getenv("RETRY_BASE_SECONDS", "5")),
            max_attempts=int(os.getenv("MAX_ATTEMPTS", "5")),
            lease_seconds=int(os.getenv("LEASE_SECONDS", "30")),
            cors_origins=tuple(os.getenv("CORS_ORIGINS", ",".join(cls.cors_origins)).split(",")),
        )
        if settings.max_attempts < 1 or settings.retry_base_seconds < 0 or settings.lease_seconds < 10:
            raise RuntimeError("Invalid worker retry/lease configuration")
        return settings
