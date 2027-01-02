"""PostgreSQL stores interaction history independently of the search catalog."""
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb


class Events:
    def __init__(self, dsn):
        self.dsn = dsn
        with self.connection() as db:
            db.execute(Path(__file__).with_name("events.sql").read_text())

    def connection(self):
        return psycopg.connect(self.dsn, connect_timeout=3)

    def record(self, result):
        search_id = uuid4()
        with self.connection() as db:
            db.execute("""INSERT INTO stayrank_searches
                (search_id,query,city,mode,filters,retrieval_ms) VALUES (%s,%s,%s,%s,%s,%s)""",
                (search_id,result["query"],result["city"] or None,result["mode"],
                 Jsonb(result["filters"]),result["retrieval_ms"]))
            with db.cursor() as cursor:
                cursor.executemany("""INSERT INTO stayrank_impressions
                    (search_id,listing_id,position,keyword_rank,semantic_rank,hybrid_rank)
                    VALUES (%s,%s,%s,%s,%s,%s)""",
                    [(search_id,int(r["listing_id"]),r["position"],r["keyword_rank"],
                      r["semantic_rank"],r["hybrid_rank"]) for r in result["results"]])
        return str(search_id)

    def click(self, search_id, listing_id):
        with self.connection() as db:
            row = db.execute("""INSERT INTO stayrank_clicks (search_id,listing_id)
                SELECT search_id,listing_id FROM stayrank_impressions
                WHERE search_id=%s AND listing_id=%s
                ON CONFLICT DO NOTHING RETURNING clicked_at""",(search_id,listing_id)).fetchone()
            if row:
                return "recorded"
            if db.execute("SELECT 1 FROM stayrank_clicks WHERE search_id=%s AND listing_id=%s",
                          (search_id,listing_id)).fetchone():
                return "duplicate"
            return "unknown"


def local_dsn():
    import pgserver
    path = Path("data/postgres").resolve()
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return pgserver.get_server(path,cleanup_mode="stop").get_uri()
