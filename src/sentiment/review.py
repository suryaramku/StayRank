"""Blind human annotation for development or final test. Never read silver labels."""
import argparse
import json
import secrets
import sqlite3
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

from src.sentiment.judge import LABELS
from src.sentiment.sample import ROOT

TOKEN = secrets.token_hex(24)


def examples(split):
    rows = map(json.loads,(ROOT/"sample.jsonl").read_text().splitlines())
    return [r for r in rows if r["split"]==split]


def connect():
    db = sqlite3.connect(ROOT/"human.sqlite")
    db.execute("CREATE TABLE IF NOT EXISTS annotations (id TEXT PRIMARY KEY, label TEXT NOT NULL)")
    return db


def page(rows, saved, index=None):
    remaining = [i for i,r in enumerate(rows) if r["id"] not in saved]
    if index is None:
        index = remaining[0] if remaining else len(rows)
    total = len(rows)
    done = total-len(remaining)
    body = f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>StayRank · Guest sentiment</title><style>
    body{{background:#f6f5ef;color:#153e38;margin:9vh auto;max-width:720px;padding:20px;font:17px/1.55 system-ui}}
    progress{{width:100%;accent-color:#12534b}}h1{{font:38px Georgia}}
    blockquote{{background:white;padding:24px;margin:18px 0;border-radius:12px;font-size:22px}}
    button{{cursor:pointer;text-align:left;background:#18554c;border:0;color:white;border-radius:8px;
    padding:14px;font:inherit;margin:4px 0;width:100%}}a{{color:#18554c;margin-right:20px}}</style>
    STAYRANK · {rows[0]['split'].upper()} · {done} / {total}
    <progress value="{done}" max="{total}"></progress>"""
    if index < total:
        row = rows[index]
        body += f"""<h1>How does the guest describe {escape(row['aspect'])}?</h1>
        <blockquote>{escape(row['sentence'])}</blockquote>
        Judge only <b>{escape(row['aspect'])}</b>. Ignore the overall rating.
        <form method="post"><input type="hidden" name="token" value="{TOKEN}">
        <input type="hidden" name="i" value="{index}">"""
        for label, tip in zip(LABELS, ["No evidence about this topic", "A problem or complaint",
                                      "Mentioned factually or evenly mixed", "Praise or favorable evidence"]):
            selected = "✓ " if saved.get(row["id"]) == label else ""
            body += f'<button name="label" value="{label}">{selected}<b>{label.title()}</b> · {tip}</button>'
        body += f'</form><a href="/?i={index+1}">Skip</a>'
    else:
        body += f"<h1>{len(remaining)} remaining</h1>"
    return body+f'<a href="/?i={max(0,index-1)}">Previous</a><a href="/">Resume</a></html>'


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path != "/":
            return self.send_error(404)
        i = parse_qs(url.query).get("i",[""])[0]
        saved = dict(self.server.db.execute("SELECT id,label FROM annotations"))
        body = page(self.server.rows,saved,int(i) if i.isdecimal() and len(i)<5 else None).encode()
        self.send_response(200)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length",0))
            if not 0 < n < 512:
                return self.send_error(400)
            form = parse_qs(self.rfile.read(n).decode())
            if form["token"][0] != TOKEN:
                return self.send_error(403)
            i, label = int(form["i"][0]),form["label"][0]
            if not 0 <= i < len(self.server.rows) or label not in LABELS:
                return self.send_error(400)
        except (ValueError,KeyError,IndexError):
            return self.send_error(400)
        with self.server.db as db:
            db.execute("INSERT OR REPLACE INTO annotations VALUES(?,?)",(self.server.rows[i]["id"],label))
        self.send_response(303)
        self.send_header("Location",f"/?i={i+1}")
        self.end_headers()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--split",choices=("dev","test"),default="dev")
    with HTTPServer(("127.0.0.1",8767),Handler) as server:
        server.rows = examples(parser.parse_args().split)
        server.db = connect()
        server.serve_forever()
