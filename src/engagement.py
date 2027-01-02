"""Inspect aggregate impression and first-click counts without exposing search text."""
import os
from pathlib import Path
from src.events import Events, local_dsn


if __name__ == "__main__":
    events = Events(os.getenv("DATABASE_URL") or local_dsn())
    with events.connection() as db:
        print("Searches:",db.execute("SELECT count(*) FROM stayrank_searches").fetchone()[0])
        rows = db.execute(Path(__file__).with_suffix(".sql").read_text())
        print("Mode         Rank    Served    Clicks    CTR")
        for mode, rank, served, clicks, ctr in rows:
            print(f"{mode:<12} {rank:4} {served:9} {clicks:9} {ctr:6}%")
