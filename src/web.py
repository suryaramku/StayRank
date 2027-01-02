"""Loopback-only browser UI for the multi-city search."""
import re
from src.review_rank import rerank, explain
import os
from time import perf_counter
from html import escape


from src.local import DB, build, search

from pathlib import Path
from src.preferences import requested, amenity_index, eligible_ids
from src.review_rank import aspects
from src.constraints import parse_constraints

STYLE = Path(__file__).with_name("stay.css").read_text()


def lookup(db, query, city, mode, engine, evidence, amenities):
    modes = {"keyword": "Keyword"}
    if engine is not None:
        if evidence:
            modes["reviews"] = "Review-aware"
        modes.update(semantic="Semantic", hybrid="Hybrid")
    if mode not in modes:
        mode = "hybrid" if engine else "keyword"
    cities = db.execute("SELECT city,count(*) FROM stays GROUP BY city").fetchall()
    mentioned = [c for c, _ in cities if re.search(r"\b"+re.escape(c)+r"\b", query.lower())]
    if len(mentioned) == 1:
        city = mentioned[0]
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
    items = []
    for rank, ((lid,c,price,room,name),kw,sem) in enumerate(results,1):
        area = db.execute("SELECT area FROM stays WHERE rowid=?", (lid,)).fetchone()[0]
        items.append(dict(listing_id=str(lid),position=rank,city=c,price=price,room=room,
                          name=name,area=area,keyword_rank=kw,semantic_rank=sem,
                          hybrid_rank=original.get(lid,rank if mode=="hybrid" else None),
                          feedback=explain(evidence.get(lid),query) if mode=="reviews" else None))
    return dict(query=query,city=city,mode=mode,filters={**filters,"amenities":required},
                retrieval_ms=round(elapsed,2),results=items,search_id=None), modes, cities


def page(db, query, city, mode="reviews", engine=None, evidence=None, amenities=None, record=None, cached=None):
    result,modes,cities = cached or lookup(db,query,city,mode,engine,evidence,amenities)
    city, mode, filters = result["city"],result["mode"],result["filters"]
    required, elapsed, results = filters["amenities"],result["retrieval_ms"],result["results"]
    search_id = record(result) if record and query else None
    selector = "".join(f'<option value="{key}" {"selected" if mode == key else ""}>{label}</option>'
                       for key, label in modes.items())
    options = "".join(f'<option value="{escape(c)}" {"selected" if city == c else ""}>{escape(c.title())} ({n:,})</option>'
                      for c, n in cities)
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
    for item in results:
        lid, c, price, room, name, area, rank, kw, sem = (
            item[k] for k in ("listing_id","city","price","room","name","area","position","keyword_rank","semantic_rank"))
        location = " · ".join(escape(v) for v in (area,c.title(),room) if v)
        review = ""
        why = f"Keyword rank {kw or '—'} · Semantic rank {sem or '—'}"
        if mode=="reviews":
            review = f"""<p>{escape(item["feedback"])}</p>"""
            if topics:
                why += f"<p>Before guest feedback #{item['hybrid_rank']} · After #{rank}. "
                why += "Warnings count twice as much as praise. A few mentions have less influence. Missing evidence adds no bonus or penalty.</p>"
        if required:
            why += "<p>Listed amenities include " + escape(", ".join(required)) + ".</p>"
        cards.append(f"""<article><em>{rank:02d}</em><div>
          <h3><a data-listing="{lid}" href="https://www.airbnb.com/rooms/{lid}" target="_blank" rel="noopener noreferrer">{escape(name)} ↗</a></h3>
          <small>{location}</small>{review}
          <details><summary>Why this result?</summary><div>{why}</div>
          <small>Ranks come from the top 50 per method. A dash means absent or unused.</small></details></div>
          <div><b>${price:,.2f}</b><br><small>per night</small></div></article>""")
    cards = "".join(cards) or "<article style='display:block'>No matches. Try removing an amenity, raising your budget or changing the city.</article>"
    notice = "Search text, returned ranks and first clicks are saved in PostgreSQL." if record else "Preview only. Submit a search to start local logging." if record is False else ""
    if record and query and not search_id:
        notice = "Search history unavailable. This search was not saved."
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>StayRank · Find a stay</title><style>{STYLE}</style>
    <header><strong>StayRank</strong><small>{sum(n for _, n in cities):,} stays · {len(cities)} cities · USD</small></header>
    <main data-search="{search_id or ''}"><h1>What matters for your stay?</h1>
    <form><input name="q" aria-label="Describe your stay" maxlength="180" required value="{escape(query)}" placeholder="Quiet apartment with Wi-Fi under $150">
    <select name="city" aria-label="City"><option value="">All cities</option>{options}</select>
    <select name="mode" aria-label="Ranking method">{selector}</select><button>Search</button></form>
    <small>{notice}</small><nav>Try <a href="/?q=quiet+apartment+in+Chicago+under+%24150">Quiet Chicago stay</a>
    <a href="/?q=Seattle+with+Wi-Fi+and+a+workspace">Seattle work trip</a>
    <a href="/?q=pet-friendly+Austin+with+free+parking">Austin with a dog</a></nav>
    <aside>Filters {chip_html or "· None"}</aside>
    <small>{info} A single city in your query overrides the dropdown.</small>
    <section><h2>{len(results)} top matches</h2><small>{modes[mode]} search · {elapsed:.0f} ms · Cache {result.get('cache','disabled')}</small></section>
    {cards}</main><footer>Snapshot prices. Check current availability and fees on Airbnb.
    <a href="https://insideairbnb.com/get-the-data/">Inside Airbnb · CC BY 4.0</a></footer>
    <small>Guest feedback uses English phrase counts. Other preferences may only affect text similarity.</small>""" + CLICK_SCRIPT + "</html>"


CLICK_SCRIPT = """<script>
function logClick(event) {
  const link = event.target.closest('a[data-listing]');
  const id = document.querySelector('main').dataset.search;
  if (!link || !id || event.button > 1) return;
  fetch('/api/clicks', {method:'POST', keepalive:true,
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({search_id:id, listing_id:link.dataset.listing})
  }).catch(() => {});
}
document.addEventListener('click', logClick);
document.addEventListener('auxclick', logClick);
</script>"""


if __name__ == "__main__":
    import uvicorn
    if not DB.exists():
        build()
    uvicorn.run("src.serve:create_app", factory=True, host="127.0.0.1",
                port=int(os.environ.get("STAYRANK_PORT",8765)), access_log=False)
