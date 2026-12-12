import os
from dataclasses import dataclass
from pathlib import Path

DEFAULT_CHECKS_PATH = Path(__file__).resolve().parents[2] / "dq" / "checks"


@dataclass(frozen=True)
class Violation:
    check: str
    rows: int
    sample: list[tuple]


def run_checks(conn, table: str, ds, checks_path=None) -> list[Violation]:
    root = Path(checks_path or os.environ.get("DQ_CHECKS_PATH") or DEFAULT_CHECKS_PATH)
    folder = root / table
    paths = sorted(folder.glob("*.sql"))
    if not paths:
        raise FileNotFoundError(f"no checks for {table} under {root}")
    found = []
    for path in paths:
        rows = conn.execute(path.read_text(), {"ds": ds}).fetchall()
        if rows:
            found.append(Violation(path.stem, len(rows), rows[:5]))
    return found
