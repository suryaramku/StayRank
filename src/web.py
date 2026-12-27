"""Loopback-only browser UI for the SQLite search baseline."""
import sqlite3
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
from src.local import DB, build, search

STYLE = """
body{background:#f6f5ef;color:#133d36;margin:7vh auto;width:min(92%,850px);font:16px system-ui}
h1{font:normal 54px Georgia;margin:12px 0}small{letter-spacing:2px;font-weight:bold}
form,article{display:flex;gap:12px;align-items:center;flex-wrap:wrap}
form{margin:30px 0}input,select,button{font:inherit;padding:14px;border:1px solid #bbc9bf;border-radius:10px}
input{flex:1;min-width:190px}button{background:#13574b;color:white;cursor:pointer}
article{border-top:1px solid #ccd6ce;padding:18px 0}div{flex:1}a{color:inherit;font-size:18px;font-weight:600}
p{margin:6px 0;color:#476860}b{font-size:20px}
"""


def page(db, query, city):
    cities = db.execute("SELECT city,count(*) FROM stays GROUP BY city").fetchall()
    options = "".join(f'<option value="{escape(c)}" {"selected" if city == c else ""}>{escape(c.title())} ({n:,})</option>'
                      for c, n in cities)
    results = search(db, query, city) if query else []
    cards = "".join(f"""<article><div><a href="https://www.airbnb.com/rooms/{lid}">{escape(name)}</a>
        <p>{escape(c.title())} · {escape(room)}</p></div><b>${price:,.2f}</b> / night</article>"""
                    for lid, c, price, room, name in results)
    if query and not results:
        cards = "<p>No matches. Try another city, budget or keyword.</p>"
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>StayRank</title><style>{STYLE}</style>
    <small>STAYRANK / LOCAL SEARCH</small><h1>Find a stay</h1>
    <p>{sum(n for _, n in cities):,} listings · BM25 search · Snapshot prices and availability may change.</p>
    <form><select name="city" aria-label="City"><option value="">All cities</option>{options}</select>
    <input name="q" aria-label="Search" maxlength="180" value="{escape(query)}" placeholder="Quiet studio under $150">
    <button>Search</button></form>{cards}</html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path != "/":
            return self.send_error(404)
        args = parse_qs(url.query, keep_blank_values=True)
        with sqlite3.connect(DB) as db:
            body = page(db, args.get("q", ["quiet studio under $150"])[0][:180],
                        args.get("city", [""])[0]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    if not DB.exists():
        build()
    with ThreadingHTTPServer(("127.0.0.1", 8765), Handler) as server:
        print("Open http://127.0.0.1:8765  (Ctrl+C to stop)", flush=True)
        server.serve_forever()
