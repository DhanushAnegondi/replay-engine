import os
from dataclasses import dataclass
from pathlib import Path


def _required(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"missing required env var {name}")
    return value


@dataclass(frozen=True)
class Settings:
    warehouse_dsn: str
    raw_path: Path
    dq_checks_path: Path
    alert_webhook_url: str | None

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            warehouse_dsn=_required("WAREHOUSE_DSN"),
            raw_path=Path(_required("RAW_DATA_PATH")),
            dq_checks_path=Path(_required("DQ_CHECKS_PATH")),
            alert_webhook_url=os.environ.get("ALERT_WEBHOOK_URL") or None,
        )
