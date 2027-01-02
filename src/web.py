"""Loopback-only browser UI for the multi-city search."""
import re
from src.review_rank import rerank, explain
import os
from time import perf_counter
from html import escape
from wsgiref.simple_server import make_server

from src.local import DB, build, search

from pathlib import Path
from src.preferences import requested, amenity_index, eligible_ids
from src.review_rank import aspects
from src.constraints import parse_constraints

STYLE = Path(__file__).with_name("stay.css").read_text()


def page(db, query, city, mode="reviews", engine=None, evidence=None, amenities=None):
    modes = {"keyword": "Keyword"}
    if engine is not None:
        if evidence:
            modes["reviews"] = "Review-aware"
        modes.update(semantic="Semantic", hybrid="Hybrid")
    if mode not in modes:
        mode = "hybrid" if engine else "keyword"
    selector = "".join(f'<option value="{key}" {"selected" if mode == key else ""}>{label}</option>'
                       for key, label in modes.items())
    cities = db.execute("SELECT city,count(*) FROM stays GROUP BY city").fetchall()
    mentioned = [c for c, _ in cities if re.search(r"\b"+re.escape(c)+r"\b", query.lower())]
    if len(mentioned) == 1:
        city = mentioned[0]
    options = "".join(f'<option value="{escape(c)}" {"selected" if city == c else ""}>{escape(c.title())} ({n:,})</option>'
                      for c, n in cities)
    start = perf_counter()
    filters = parse_constraints(query)
    required = requested(query)
    if required and amenities is None:
        amenities = amenity_index(db)
    allowed = eligible_ids(amenities, required)
    results = []
    original = {}
    if query:
        if engine:
            if mode == "reviews":
                pool = engine.rank(db, query, city, "hybrid", 50, allowed)
                original = {item[0][0]: i for i,item in enumerate(pool,1)}
                results = rerank(pool, evidence, query)[:10]
            else:
                results = engine.rank(db, query, city, mode, allowed=allowed)
        else:
            results = [(row, i, None) for i, row in enumerate(search(db, query, city, allowed=allowed), 1)]
    elapsed = (perf_counter() - start) * 1000
    chips = ([city.title()] if city else []) + required
    if "max_price" in filters:
        chips.append(f"Up to ${filters['max_price']:g}")
    if "room_type" in filters:
        chips.append(filters["room_type"])
    chip_html = "".join(f"<span>{escape(c)}</span>" for c in chips)
    topics = aspects(query) if mode=="reviews" else []
    cues = " and ".join({1:"quietness",3:"Wi-Fi quality"}[i] for i in topics)
    info = f"Guest feedback affects order for {cues}." if cues else "Order uses listing text and your selected search method."
    cards = []
    for rank, ((lid,c,price,room,name), kw,sem) in enumerate(results,1):
        area = db.execute("SELECT area FROM stays WHERE rowid=?", (lid,)).fetchone()[0]
        location = " · ".join(escape(v) for v in (area,c.title(),room) if v)
        review = ""
        why = f"Keyword rank {kw or '—'} · Semantic rank {sem or '—'}"
        if mode=="reviews":
            row = evidence.get(lid)
            review = f"<p>{explain(row,query)}</p>"
            if topics:
                why += f"<p>Before guest feedback #{original[lid]} · After #{rank}. "
                why += "Warnings count twice as much as praise. A few mentions have less influence. Missing evidence adds no bonus or penalty.</p>"
        if required:
            why += "<p>Listed amenities include " + escape(", ".join(required)) + ".</p>"
        cards.append(f"""<article><em>{rank:02d}</em><div>
          <h3><a href="https://www.airbnb.com/rooms/{lid}" target="_blank" rel="noopener noreferrer">{escape(name)} ↗</a></h3>
          <small>{location}</small>{review}
          <details><summary>Why this result?</summary><div>{why}</div>
          <small>Ranks come from the top 50 per method. A dash means absent or unused.</small></details></div>
          <div><b>${price:,.2f}</b><br><small>per night</small></div></article>""")
    cards = "".join(cards) or "<article style='display:block'>No matches. Try removing an amenity, raising your budget or changing the city.</article>"
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>StayRank · Find a stay</title><style>{STYLE}</style>
    <header><strong>StayRank</strong><small>{sum(n for _, n in cities):,} stays · {len(cities)} cities · USD</small></header>
    <main><h1>What matters for your stay?</h1>
    <form><input name="q" aria-label="Describe your stay" maxlength="180" required value="{escape(query)}" placeholder="Quiet apartment with Wi-Fi under $150">
    <select name="city" aria-label="City"><option value="">All cities</option>{options}</select>
    <select name="mode" aria-label="Ranking method">{selector}</select><button>Search</button></form>
    <nav>Try <a href="/?q=quiet+apartment+in+Chicago+under+%24150">Quiet Chicago stay</a>
    <a href="/?q=Seattle+with+Wi-Fi+and+a+workspace">Seattle work trip</a>
    <a href="/?q=pet-friendly+Austin+with+free+parking">Austin with a dog</a></nav>
    <aside>Filters {chip_html or "· None"}</aside>
    <small>{info} A single city in your query overrides the dropdown.</small>
    <section><h2>{len(results)} top matches</h2><small>{modes[mode]} search · {elapsed:.0f} ms</small></section>
    {cards}</main><footer>Snapshot prices. Check current availability and fees on Airbnb.
    <a href="https://insideairbnb.com/get-the-data/">Inside Airbnb · CC BY 4.0</a></footer>
    <small>Guest feedback uses English phrase counts. Other preferences may only affect text similarity.</small></html>"""


if __name__ == "__main__":
    from src.serve import create_app
    if not DB.exists():
        build()
    port = int(os.environ.get("STAYRANK_PORT", 8765))
    with make_server("127.0.0.1",port,create_app()) as server:
        print(f"Open http://127.0.0.1:{port}",flush=True)
        server.serve_forever()
