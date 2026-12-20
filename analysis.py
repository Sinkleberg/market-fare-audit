"""Pair quarterly DOT city markets by ID and reconcile independent PDF spot checks."""

import argparse
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median

from snapshot import read_csv


DATA = Path(__file__).with_name("data")
BOSTON = "30721"
PERIODS = ("2024", "2025")
PRICE_AND_SHARE = ("passengers", "fare", "large_ms", "fare_lg", "lf_ms", "fare_low")


def amount(value):
    value = Decimal(value)
    if not value.is_finite() or value < 0:
        raise ValueError("Unusable numeric source amount.")
    return value


def with_boston(row):
    one, two = row["citymarketid_1"], row["citymarketid_2"]
    if [one, two].count(BOSTON) != 1 or not all(re.fullmatch(r"[0-9]{5}", item) for item in (one, two)):
        raise ValueError("Expected an unambiguous Boston city-market row.")
    return (two, "1", "2") if one == BOSTON else (one, "2", "1")


def make_lookup(rows):
    by_code = defaultdict(list)
    for record in rows:
        by_code[record["Code"]].append(record["Description"])
    return by_code


def lookup(by_code, code, description, reasons):
    candidates = by_code.get(code, ())
    if len(candidates) != 1 or not candidates[0].strip():
        reasons.append(f"{description}: {code or 'blank'} matched {len(candidates)} rows")
        return None
    return candidates[0]


def money(value):
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def pair_audit(fares, airport_rows, market_rows, carrier_rows):
    labels, carriers = make_lookup(market_rows), make_lookup(carrier_rows)
    by_route = defaultdict(lambda: defaultdict(list))
    for offset, row in enumerate(fares, start=2):
        city, _, _ = with_boston(row)
        if row["year"] not in PERIODS or row["quarter"] != "1":
            raise ValueError("Fare row falls outside the two first-quarter windows.")
        by_route[city][row["year"]].append((offset, row))

    airports = defaultdict(list)
    identities = defaultdict(set)
    for offset, row in enumerate(airport_rows, start=2):
        city, origin, dest = with_boston(row)
        if row["year"] not in PERIODS or row["quarter"] != "1":
            raise ValueError("Airport row falls outside the two first-quarter windows.")
        origin_id, dest_id = row["airportid_" + origin], row["airportid_" + dest]
        origin_code, dest_code = row["airport_" + origin], row["airport_" + dest]
        if not all(re.fullmatch(r"[0-9]{5}", key) for key in (origin_id, dest_id)):
            raise ValueError("Airport input contains a malformed airport ID.")
        identities[origin_id].add((BOSTON, origin_code))
        identities[dest_id].add((city, dest_code))
        airports[city, row["year"]].append({
            "line": offset, "a": origin_code, "b": dest_code, "aid": origin_id, "bid": dest_id,
        })

    output = []
    for city, periods in sorted(by_route.items()):
        reasons = []
        for year in PERIODS:
            count = len(periods[year])
            if count != 1:
                reasons.append(f"{year} Q1 fare rows: {count}")
        city_name = lookup(labels, city, "City market ID", reasons)
        origin_name = lookup(labels, BOSTON, "Boston city market ID", reasons)
        selected, sums = {}, {}
        for year in PERIODS:
            if len(periods[year]) != 1:
                continue
            line, source = periods[year][0]
            try:
                numeric = {tag: amount(source[tag]) for tag in PRICE_AND_SHARE}
                miles = int(source["nsmiles"])
                if miles not in range(500, 1000) or numeric["fare"] <= 0:
                    raise ValueError("Invalid distance or average fare.")
                if any(numeric[key] > 1 for key in ("large_ms", "lf_ms")):
                    raise ValueError("Market shares must be fractions between zero and one.")
                if numeric["fare_low"] > numeric["fare_lg"]:
                    raise ValueError("Published low-fare value exceeds the largest carrier's fare.")
                largest = lookup(carriers, source["carrier_lg"], f"{year} largest carrier", reasons)
                lowest = lookup(carriers, source["carrier_low"], f"{year} lowest-fare carrier", reasons)
            except (ArithmeticError, ValueError):
                reasons.append(f"{year} invalid fare, fare relationship, share or distance")
                continue
            gap = numeric["fare_lg"] - numeric["fare_low"]
            sums[year] = numeric["fare"], gap, numeric["passengers"], miles
            selected[year] = {
                "line": line, "miles": miles, "average": money(numeric["fare"]),
                "pax": float(numeric["passengers"]), "lg": source["carrier_lg"], "lg_name": largest,
                "lg_fare": money(numeric["fare_lg"]), "lg_share": float(numeric["large_ms"]),
                "low": source["carrier_low"], "low_name": lowest,
                "low_fare": money(numeric["fare_low"]), "low_share": float(numeric["lf_ms"]),
                "gap": money(gap), "per_100": money(numeric["fare"] * 100 / miles),
            }
        if len(sums) == 2 and sums["2024"][3] != sums["2025"][3]:
            reasons.append("Reported nonstop distance changed between quarters")
        airport_summary, airport_quality = {}, []
        for year in PERIODS:
            subset = airports[city, year]
            keys = Counter((item["aid"], item["bid"]) for item in subset)
            if any(count > 1 for count in keys.values()):
                airport_quality.append(f"{year} duplicate airport-pair ID")
            if any(len(identities[item[key]]) != 1 or not item["a"] or not item["b"]
                   for item in subset for key in ("aid", "bid")):
                airport_quality.append(f"{year} unresolved airport ID")
            if subset and not periods[year]:
                airport_quality.append(f"{year} airport rows without city-pair fare row")
            airport_summary[year] = {
                "pax_pairs": len(subset), "boston": sorted({item["a"] for item in subset}),
                "other": sorted({item["b"] for item in subset}), "lines": [item["line"] for item in subset],
            }
        verdict = "Compare" if not reasons else "Hold"
        metrics = None
        if verdict == "Compare":
            old, new = sums["2024"], sums["2025"]
            change = (new[0] / old[0]) - 1
            matches_screen = min(old[1], new[1]) >= 50 and min(old[2], new[2]) >= 1000 and not airport_quality
            metrics = {"change_usd": money(new[0] - old[0]), "change_ratio": float(change),
                       "qualifies": matches_screen, "min_daily_pax": float(min(old[2], new[2]))}
        place = city_name.split(",", 1)[0].split(" (", 1)[0] if city_name else f"City market {city}"
        output.append({
            "market_id": city, "city": city_name, "place": place, "origin": origin_name, "status": verdict,
            "reasons": reasons, "source_lines": {yr: [offset for offset, _ in periods[yr]] for yr in PERIODS},
            "periods": selected, "airports": airport_summary, "airport_warnings": airport_quality, "metrics": metrics,
        })

    orphans = sorted(f"{year} Q1 / city {city}" for city, year in airports if city not in by_route)
    return output, orphans


def nearest(value):
    return str(Decimal(value).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def verify_pdf(fares, spots):
    indexed = {(row["year"], with_boston(row)[0]): row for row in fares}
    results = []
    for spot in spots:
        raw = indexed[spot["year"], spot["market_id"]]
        checks = {
            "distance": raw["nsmiles"], "pax": nearest(raw["passengers"]),
            "market_fare": nearest(raw["fare"]), "large": raw["carrier_lg"],
            "large_share_pct": nearest(Decimal(raw["large_ms"]) * 100), "large_fare": nearest(raw["fare_lg"]),
            "low": raw["carrier_low"], "low_share_pct": nearest(Decimal(raw["lf_ms"]) * 100),
            "low_fare": nearest(raw["fare_low"]),
        }
        if checks != {key: spot[key] for key in checks}:
            raise ValueError(f"PDF and API differ on {spot['year']} / market {spot['market_id']}.")
        results.append({"year": spot["year"], "market_id": spot["market_id"], "pdf_page": int(spot["pdf_page"]),
                        "fields": len(checks)})
    return results


def audit(source=DATA):
    provenance = json.loads((source / "provenance.json").read_bytes())
    for rec in provenance["sources"]:
        path = source / rec["file"]
        if sha256(path.read_bytes()).hexdigest() != rec["sha256"] or len(read_csv(path)) != rec["rows"]:
            raise ValueError(f"Public snapshot changed: {path.name}")
    fares, airports, markets, carriers = [
        read_csv(source / name) for name in ("fares.csv", "airports.csv", "markets.csv", "carriers.csv")
    ]
    compared, orphans = pair_audit(fares, airports, markets, carriers)
    valid = [row for row in compared if row["status"] == "Compare"]
    selected = [row for row in valid if row["metrics"]["qualifies"]]
    priority = max(selected, key=lambda row: row["metrics"]["min_daily_pax"]) if selected else None
    spots = read_csv(source / "pdf-spots.csv")
    spot_receipts = verify_pdf(fares, spots)
    return {
        "markets": compared, "orphans": orphans, "pair_count": len(valid), "hold_count": len(compared) - len(valid),
        "median_market_change": median(row["metrics"]["change_ratio"] for row in valid),
        "latest_distinct_carrier_count": sum(row["periods"]["2025"]["lg"] != row["periods"]["2025"]["low"]
                                             for row in valid),
        "priority_market_id": priority["market_id"] if priority else None, "screen_count": len(selected),
        "pdf_spots": spot_receipts, "pdf_fields": sum(spot["fields"] for spot in spot_receipts),
        "raw": {"fares": fares, "airports": airports, "markets": markets, "carriers": carriers, "spots": spots},
        "provenance": provenance,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    record = audit()
    args.output.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f'{record["pair_count"]} comparable markets, {record["hold_count"]} held, '
          f'{record["pdf_fields"]} PDF field checks. Priority city ID {record["priority_market_id"]}.')


if __name__ == "__main__":
    main()
