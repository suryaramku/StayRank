"""Single-reviewer, localhost-only grading interface."""
import html
import json
import secrets
import sqlite3
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit
from src.catalog import fingerprint
from src.local import DB
from src.evaluation.report import ROOT, evaluate, key, labels, load, summary

TOKEN = secrets.token_hex(24)
esc = html.escape
STYLE = """
body{background:#f6f5ef;color:#153e38;margin:5vh auto;padding:0 18px;max-width:780px;font:16px/1.5 system-ui}
a{color:#126355}h1{font:36px Georgia;margin:12px 0}h2{font-size:20px}
article{padding:18px 24px;background:white;border:1px solid #ddd;border-radius:14px}
button{padding:12px;border-radius:9px;background:#15554b;color:white;font:inherit;border:none;cursor:pointer}
form,nav{display:flex;gap:10px;flex-wrap:wrap;margin:15px 0}progress{width:100%;accent-color:#15554b}
small{letter-spacing:1px}details{overflow-wrap:anywhere}pre{white-space:pre-wrap}
"""


def screen(data, db, catalog, split, pos=None):
    saved = labels(db)
    items = [(q, i) for q in data["human"] if q["split"] == split for i in q["pool"]]
    todo = [j for j, (q,i) in enumerate(items) if key(data,q,i) not in saved]
    done = len(items)-len(todo)
    if pos is None:
        pos = todo[0] if todo else len(items)
    out = f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>StayRank · Relevance review</title><style>{STYLE}</style>
    <small>STAYRANK / {split.upper()} · {done} OF {len(items)} GRADED</small>
    <progress max="{len(items)}" value="{done}"></progress>"""
    if 0 <= pos < len(items):
        q, lid = items[pos]
        name, area, price, room, desc, tags = catalog.execute(
            "SELECT name,area,price,room,description,amenities FROM stays WHERE rowid=?", (lid,)).fetchone()
        old = saved.get(key(data,q,lid))
        out += f"""<h1>{esc(q['query'])}</h1><b>{esc(q['city'].title())}</b> · {esc(q['rubric'])}
        <p>Grade the evidence in the listing. Ignore its overall appeal. Leave uncertain cases ungraded if you need to revisit them.</p>
        <article><h2>{esc(name)}</h2>{esc(area)} · {esc(room)} · ${price:.2f} per night
        <p>{esc(desc)}</p><details><summary>Amenities</summary>{esc(', '.join(json.loads(tags or '[]')))}</details></article>
        <p>0 = contradicts the request or irrelevant · 1 = weak evidence · 2 = good match with some uncertainty · 3 = clear support for all requested features</p>
        <form method="post"><input type="hidden" name="token" value="{TOKEN}">
        <input type="hidden" name="pos" value="{pos}"><input type="hidden" name="split" value="{split}">"""
        for i, text in enumerate(["Irrelevant","Weak","Good","Excellent"]):
            out += f'<button name="grade" value="{i}">{i} · {text} {"✓" if old == i else ""}</button>'
        out += "</form>"
    else:
        out += "<h1>Review progress</h1>"
    out += f'<nav><a href="/?split={split}&pos={max(0,pos-1)}">Previous</a>'
    if pos+1 < len(items):
        out += f'<a href="/?split={split}&pos={pos+1}">Next without grading</a>'
    out += f'<a href="/?split={split}">Resume</a><a href="/?split=dev">Dev</a><a href="/?split=test">Held-out test</a></nav>'
    rows, total = evaluate(data, saved, split)
    out += f"<p>{len(rows)//3} of {total} queries fully graded. Only complete queries count.</p>"
    if rows:
        out += "<details><summary>Show scores</summary><pre>"+esc(json.dumps(summary(rows), indent=2))+"</pre></details>"
    return out+"</html>"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path != "/":
            return self.send_error(404)
        args = parse_qs(url.query)
        split = args.get("split", ["dev"])[0]
        if split not in ("dev","test"):
            return self.send_error(400)
        pos = args.get("pos", [""])[0]
        body = screen(self.server.data, self.server.db, self.server.catalog, split,
                      int(pos) if pos.isdecimal() and len(pos)<6 else None).encode()
        self.send_response(200)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", 0))
            if not 0 < n < 1024:
                return self.send_error(400)
            args = parse_qs(self.rfile.read(n).decode())
            if args["token"][0] != TOKEN:
                return self.send_error(403)
            pos, grade, split = int(args["pos"][0]), int(args["grade"][0]), args["split"][0]
            data = self.server.data
            items = [(q,i) for q in data["human"] if q["split"] == split for i in q["pool"]]
            if grade not in range(4) or pos < 0:
                return self.send_error(400)
            q, lid = items[pos]
        except (KeyError, IndexError, ValueError):
            return self.send_error(400)
        with self.server.db as db:
            db.execute("INSERT OR REPLACE INTO grades VALUES(?,?,?,?,?,?)", (*key(data,q,lid), grade))
        self.send_response(303)
        self.send_header("Location", f"/?split={split}&pos={pos+1}")
        self.end_headers()


if __name__ == "__main__":
    with HTTPServer(("127.0.0.1",8766), Handler) as server:
        server.data = load()
        if server.data["digest"] != fingerprint():
            raise ValueError("Catalog changed. Rebuild the evaluation pool.")
        server.catalog = sqlite3.connect(DB)
        server.db = sqlite3.connect(ROOT / "labels.sqlite")
        labels(server.db)
        server.serve_forever()
