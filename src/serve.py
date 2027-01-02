"""FastAPI serves both the browser and JSON clients from one search path."""
import logging
import os
import sqlite3
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
import psycopg

from src.cache import RankingCache
from src.events import Events, local_dsn
from src.local import DB
from src.preferences import amenity_index
from src.review_rank import load_reviews
from src.web import lookup, page


class Click(BaseModel):
    search_id: UUID
    # JSON numbers can lose precision for Airbnb IDs in JavaScript.
    listing_id: str = Field(pattern=r"^[1-9][0-9]{0,18}$")


def create_app():
    dsn = os.getenv("DATABASE_URL")
    if not dsn and os.getenv("STAYRANK_LOCAL_PG") == "1":
        dsn = local_dsn()
    events = Events(dsn) if dsn else None
    engine = None
    with sqlite3.connect(DB) as db:
        if DB.with_suffix(".npz").exists():
            from src.hybrid import CatalogSearch
            engine = CatalogSearch(db)
        amenities = amenity_index(db)
    evidence = load_reviews() if engine else {}
    app = FastAPI(title="StayRank",version="2.0")

    cache = RankingCache.configured(DB, engine)

    def ranked(q,city,mode):
        def compute(text,location,method):
            with sqlite3.connect(DB) as db:
                return lookup(db,text,location,method,engine,evidence,amenities)
        return cache.run(compute,q,city,mode)

    @app.get("/api/cache")
    def cache_stats():
        return cache.stats()

    def record(result):
        try:
            return events.record(result)
        except psycopg.Error:
            logging.warning("Could not persist search")
            return None

    @app.middleware("http")
    async def headers(request, call_next):
        response = await call_next(request)
        response.headers.update({"Referrer-Policy":"no-referrer","Cache-Control":"no-store",
                                 "X-Content-Type-Options":"nosniff"})
        return response

    @app.get("/health")
    def health():
        state = "disabled"
        if events:
            try:
                with events.connection() as db:
                    db.execute("SELECT 1")
                state = "ready"
            except psycopg.Error:
                state = "unavailable"
        return {"search":"ready","postgres":state,"review_index":bool(evidence)}

    @app.get("/",response_class=HTMLResponse,include_in_schema=False)
    def home(q: str | None=Query(None,max_length=180),city: str=Query("",max_length=60),
             mode: str="reviews"):
        query = "quiet apartment in Chicago under $150" if q is None else q.strip()
        return page(None,query,city,mode,engine,evidence,amenities,
                    (record if q is not None else False) if events else None,
                    cached=ranked(query,city,mode))

    @app.get("/api/search")
    def search(q: str=Query(min_length=1,max_length=180),city: str=Query("",max_length=60),
               mode: Literal["keyword","semantic","hybrid","reviews"]="reviews"):
        """Return ranked stays. A null search_id means logging is disabled or failed."""
        if not q.strip():
            raise HTTPException(422,"Enter a search query")
        result,_,_ = ranked(q.strip(),city,mode)
        if events:
            result["search_id"] = record(result)
        return result

    @app.post("/api/clicks")
    def click(event: Click):
        """Count only the first click on a listing returned by this search."""
        if not events:
            raise HTTPException(503,"Logging disabled")
        lid = int(event.listing_id)
        if lid >= 2**63:
            raise HTTPException(422,"Invalid listing ID")
        try:
            status = events.click(event.search_id,lid)
        except psycopg.Error:
            raise HTTPException(503,"Logging unavailable")
        if status == "unknown":
            raise HTTPException(404,"Listing was not returned for this search")
        return {"status":status}

    return app
