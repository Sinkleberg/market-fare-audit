"""Optionally re-download only the bounded public datasets recorded in the audit."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from snapshot import PARTS


DATA = Path(__file__).with_name("data")
HOSTS = {"data.transportation.gov", "www.transtats.bts.gov", "transtats.bts.gov"}
CAP = 600_000


def fetch(url, destination):
    loc = urlsplit(url)
    if loc.scheme != "https" or loc.hostname not in HOSTS:
        raise ValueError("Only the recorded public U.S. DOT data routes are allowed.")
    request = Request(url, headers={"User-Agent": "Public airfare research / bounded audit"})
    with urlopen(request, timeout=12) as reply:
        final = urlsplit(reply.geturl())
        if final.scheme != "https" or final.hostname not in HOSTS:
            raise ValueError("Unexpected provider redirect.")
        data = reply.read(CAP + 1)
        if len(data) > CAP:
            raise ValueError("Source exceeded the bounded download size.")
        row = {
            "name": destination.name, "url": url, "final_url": reply.geturl(), "bytes": len(data),
            "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
    with destination.open("xb") as target:
        target.write(data)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for raw public responses")
    args = parser.parse_args()
    provenance = json.loads((DATA / "provenance.json").read_bytes())
    urls = {item["file"]: item["url"] for item in provenance["sources"]}
    args.output.mkdir()
    licenses = [
        fetch(provenance["metadata"][key], args.output / name)
        for key, name in (("table_1", "table-1-meta.json"), ("table_1a", "table-1a-meta.json"))
    ]
    rows = [fetch(urls[out], args.output / name) for name, out in PARTS.items()]
    for filename, evidence in (
        ("retrieval-initial.json", licenses), ("retrieval-band.json", rows)
    ):
        (args.output / filename).write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(f"{len(licenses) + len(rows)} bounded official responses. Reconcile before replacing any snapshot.")


if __name__ == "__main__":
    main()
