#!/usr/bin/env python3
"""Fetch GenRank.com API v2 paths and keep the answers as files.

The key is read from the GENRANK_API_KEY environment variable and is never
printed or written. PATHS holds one API path per line, for example
/runs?language=ko . Each answer is saved under data/raw/<OUT>/ .
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

BASE = "https://www.genrank.com/api/v2"
GAP_SECONDS = 2.2  # stays under 30 requests a minute


def file_name(path: str) -> str:
    name = re.sub(r"[^A-Za-z0-9가-힣._-]+", "_", path.strip("/"))
    return (name[:150] or "root") + ".json"


def get(path: str, key: str):
    req = urllib.request.Request(
        BASE + path,
        headers={"Authorization": "Bearer " + key, "Accept": "application/json",
                 "User-Agent": "genrank-contest-fetch/1.0"},
    )
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=40) as res:
                return res.status, json.loads(res.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            body = err.read().decode("utf-8", "replace")[:500]
            if err.code == 429 and attempt < 3:
                time.sleep(25 * (attempt + 1))
                continue
            return err.code, {"error_body": body}
        except Exception as err:  # network trouble: try again, then give up
            if attempt < 3:
                time.sleep(5)
                continue
            return 0, {"error_body": str(err)[:300]}


def main() -> int:
    key = os.environ.get("GENRANK_API_KEY", "").strip()
    if not key:
        print("GENRANK_API_KEY is not set. Add it under Settings > Secrets and variables > Actions.")
        return 1
    paths = [p.strip() for p in os.environ.get("PATHS", "").splitlines() if p.strip()]
    paths = [p for p in paths if p.startswith("/") and ".." not in p][:400]
    if not paths:
        print("No paths given.")
        return 1
    out = re.sub(r"[^A-Za-z0-9_-]+", "-", os.environ.get("OUT", "probe")).strip("-") or "probe"
    folder = os.path.join("data", "raw", out)
    os.makedirs(folder, exist_ok=True)
    index = []
    for i, path in enumerate(paths):
        if i:
            time.sleep(GAP_SECONDS)
        status, body = get(path, key)
        name = file_name(path)
        with open(os.path.join(folder, name), "w", encoding="utf-8") as fh:
            json.dump(body, fh, ensure_ascii=False, indent=1)
        index.append({"path": path, "status": status, "file": name})
        print(status, path)
    with open(os.path.join(folder, "_index.json"), "w", encoding="utf-8") as fh:
        json.dump({"fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "items": index},
                  fh, ensure_ascii=False, indent=1)
    failed = [x for x in index if x["status"] != 200]
    print(f"{len(index) - len(failed)} ok, {len(failed)} not ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
