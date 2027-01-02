"""Run only against a dedicated local benchmark database."""
import os
from pathlib import Path
import sys
from uuid import uuid4

import pgserver
import uvicorn

if __name__ == "__main__":
    sys.path.insert(0,str(Path.cwd()))
    os.environ["DATABASE_URL"] = pgserver.get_server(Path("data/bench-postgres").resolve()).get_uri()
    os.environ["STAYRANK_CACHE_VERSION"] = str(uuid4())
    os.environ["HF_HUB_OFFLINE"] = "1"
    if sys.argv[1:] == ["redis"]:
        os.environ["REDIS_URL"] = "unix://" + str(Path("data/redis/cache.sock").resolve())
    elif sys.argv[1:] == ["off"]:
        os.environ.pop("REDIS_URL",None)
    else:
        raise SystemExit("Specify redis or off")
    uvicorn.run("src.serve:create_app",factory=True,host="127.0.0.1",port=8785,access_log=False)
