"""Stage only search artifacts for Compose. No private logs or training data."""
import argparse
import os
from pathlib import Path
import secrets
import shutil
import sqlite3

target = Path("data/serving")


def prepare(fixture=False):
    if not Path(".env").exists():
        with os.fdopen(os.open(".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),"w") as f:
            print("POSTGRES_PASSWORD="+secrets.token_hex(24), file=f)
    target.mkdir(parents=True,exist_ok=True)
    if fixture:
        if any(target.iterdir()):
            raise SystemExit("CI fixture requires an empty serving directory")
        with sqlite3.connect(target/"search.sqlite") as db:
            db.execute("CREATE VIRTUAL TABLE stays USING fts5(city,price,room,name,area,amenities,description)")
            db.execute("""INSERT INTO stays VALUES ('chicago',95,'Entire home/apt','Quiet apartment','Center','[]','quiet')""")
        return
    for name in ("search.sqlite","search.npz","reviews/evidence.json"):
        dest = target/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(Path("data")/name,dest)
    model = Path("hf/hub/models--sentence-transformers--all-MiniLM-L6-v2")
    shutil.copytree(Path("data")/model,target/model,symlinks=True,dirs_exist_ok=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture",action="store_true")
    prepare(parser.parse_args().fixture)
