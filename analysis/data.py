"""Load benchmark data for analysis. Shared by the scripts in this directory."""

import os
import sys
import warnings
from pathlib import Path

import pandas as pd
import psycopg2

REPO_ROOT = Path(__file__).resolve().parent.parent
QUERIES = Path(__file__).resolve().parent / "queries"

sys.path.append(str(REPO_ROOT))
from ingest_benchmarks import _load_dotenv  # noqa: E402


def load_query(filename: str, until: pd.Timestamp | None = None) -> pd.DataFrame:
    """Run a query from analysis/queries/ in a read-only session.

    With `until`, only rows ingested before that time are kept, so that tables made
    on different days can use the same data.
    """
    _load_dotenv(str(REPO_ROOT / ".env"))
    db_url = os.environ.get("SUPABASE_DB_URL")
    if not db_url:
        raise SystemExit("Set SUPABASE_DB_URL, or put it in a .env file")

    conn = psycopg2.connect(db_url)
    try:
        conn.set_session(readonly=True)
        with warnings.catch_warnings():
            # pandas only officially supports SQLAlchemy connections
            warnings.filterwarnings("ignore", message="pandas only supports SQLAlchemy")
            rows = pd.read_sql((QUERIES / filename).read_text(), conn)
    finally:
        conn.close()

    if until is not None:
        rows = rows[rows["ingested_at"] < until]
    return rows
