"""WSGI entry point for local and hosted search."""
import sqlite3
from urllib.parse import parse_qs

from src.local import DB
from src.preferences import amenity_index
from src.review_rank import load_reviews
from src.web import page


def create_app():
    engine = None
    with sqlite3.connect(DB) as db:
        if DB.with_suffix(".npz").exists():
            from src.hybrid import CatalogSearch
            engine = CatalogSearch(db)
        amenities = amenity_index(db)
    evidence = load_reviews() if engine else {}

    def app(env, start):
        status = "200 OK"
        path = env["PATH_INFO"]
        if path == "/health":
            body = b"ok"
        elif path != "/":
            status, body = "404 Not Found", b"Not found"
        elif len(env["QUERY_STRING"]) > 4096:
            status, body = "414 URI Too Long", b"Query too long"
        else:
            args = parse_qs(env["QUERY_STRING"],keep_blank_values=True)
            with sqlite3.connect(DB) as db:
                body = page(db,args.get("q",["quiet apartment in Chicago under $150"])[0][:180],
                            args.get("city",[""])[0][:60],args.get("mode",["reviews"])[0],
                            engine,evidence,amenities).encode()
        start(status,[("Content-Type","text/html; charset=utf-8"),("Content-Length",str(len(body))),
                      ("Referrer-Policy","no-referrer"),("X-Content-Type-Options","nosniff")])
        return [body]
    return app
