"""Curate the bounded public snapshots from recorded raw DOT/BTS responses."""

import argparse
import csv
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path


PARTS = {
    "table-1-band.csv": "fares.csv",
    "table-1a-band.csv": "airports.csv",
    "city-market-lookup.csv": "markets.csv",
    "carrier-lookup-correct.csv": "carriers.csv",
}
REPORTS = {
    "2024": "https://www.transportation.gov/sites/dot.gov/files/2024-07/Domestic%20Airline%20Fares%20Consumer%20Report%202024_Q1.pdf",
    "2025": "https://www.transportation.gov/sites/dot.gov/files/2025-07/Domestic%20Airline%20Fares%20Consumer%20Report%202025_Q1.pdf",
}


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def fingerprint(path):
    return sha256(path.read_bytes()).hexdigest()


def curate(raw, target):
    freshness = {}
    for filename in ("retrieval-initial.json", "retrieval-band.json"):
        for record in json.loads((raw / filename).read_bytes()):
            if "error" not in record:
                freshness[record["name"]] = record
    licenses = [json.loads((raw / filename).read_bytes())["license"]
                for filename in ("table-1-meta.json", "table-1a-meta.json")]
    if any(license["name"] != "Public Domain U.S. Government" for license in licenses):
        raise ValueError("DOT open data reuse metadata changed.")
    fares = read_csv(raw / "table-1-band.csv")
    airports = read_csv(raw / "table-1a-band.csv")
    market_ids = {row[key] for row in fares + airports for key in ("citymarketid_1", "citymarketid_2")}
    carrier_codes = {row[key] for row in fares for key in ("carrier_lg", "carrier_low") if row[key]}
    keep = {"city-market-lookup.csv": market_ids, "carrier-lookup-correct.csv": carrier_codes}
    provenance = []
    for name, out in PARTS.items():
        source, dest = raw / name, target / out
        if name in keep:
            rows = [row for row in read_csv(source) if row["Code"] in keep[name]]
            with dest.open("w", encoding="utf-8", newline="") as out_file:
                writer = csv.DictWriter(out_file, ("Code", "Description"), lineterminator="\n")
                writer.writeheader()
                writer.writerows(sorted(rows, key=lambda row: (row["Code"], row["Description"])))
            rights = "Factual U.S. DOT/BTS identifiers and labels only"
        else:
            dest.write_bytes(source.read_bytes())
            rights = "Public Domain U.S. Government"
        record = freshness[name]
        date = datetime.fromisoformat(record["retrieved_utc"]).date().isoformat()
        provenance.append({
            "file": out, "retrieved_on": date, "retrieved_utc": record["retrieved_utc"],
            "url": record["url"], "sha256": fingerprint(dest), "rows": len(read_csv(dest)),
            "rights": rights,
        })
    result = {
        "sources": provenance, "pdf_spot_check_urls": REPORTS,
        "metadata": {
            "table_1": "https://data.transportation.gov/api/views/4f3n-jbg2.json",
            "table_1a": "https://data.transportation.gov/api/views/tfrh-tu9e.json",
            "method": "https://www.transportation.gov/policy/aviation-policy/air-fare-information-consumers",
            "license": "https://www.usa.gov/government-works",
            "bts_lookups": "https://transtats.bts.gov/DatabaseInfo.asp?DB_URL=&QO_VQ=IMI",
            "sample_transition": "https://data.bts.gov/stories/s/Air-Fares/gsyp-spgc",
        },
    }
    (target / "provenance.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    for rec in curate(args.raw, args.output)["sources"]:
        print(rec["file"], rec["rows"], rec["sha256"])


if __name__ == "__main__":
    main()
