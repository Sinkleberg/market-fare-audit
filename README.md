# Boston-area airfare audit

![Q1 2025 Boston to Atlanta metro area comparison. Delta averaged $285.70 each way and JetBlue averaged $163.14, a historical gap of $122.56.](evidence/cover.png)

[Excel analysis](evidence/boston-airfare-audit.xlsx) · [Sourced decision memo](evidence/boston-fare-memo.pdf) · [Dashboard PNG](evidence/dashboard.png) · [Download and verification record](data/provenance.json)

![Historical Boston-area airfare ranges, comparisons and pilot decision](evidence/dashboard.png)

## Decision

Begin a narrowly scoped weekly BOS-ATL fare monitor for the fictional travel buyer. Boston-Atlanta was the only paired city market meeting the pilot screen of at least 1,000 estimated passenger trips per day and a gap of USD 50 between the largest-share and lowest-average-fare carriers in **both** periods. Fix the airport pair, cabin, nonstop or connection policy, departure window, advance-purchase window and required fees before collecting comparable quotes.

| Boston-Atlanta city market | Q1 2024 | Q1 2025 |
| --- | ---: | ---: |
| Estimated each-way passenger trips/day | 2,040 | 2,085 |
| Average each-way fare, nominal USD | $259.19 | $237.73 |
| USD per 100 reported nonstop miles | $27.23 | $24.97 |
| Largest-share carrier | Delta (DL) at $309.66 | Delta (DL) at $285.70 |
| Lowest-average-fare carrier | Spirit (NK) at $112.47 | JetBlue (B6) at $163.14 |
| Gap between the carrier averages | $197.19 | $122.56 |

The average declined 8.3% while the median of the 13 paired market changes was +0.8%. Carrier averages reflect historical passenger mix and fare terms. The airport table lists BOS, MHT and PVD against ATL in both quarters, so the city-market prices cannot be assigned to BOS-ATL. [DOT fare methodology](https://www.transportation.gov/policy/aviation-policy/air-fare-information-consumers) · [Table 1 city markets](https://data.transportation.gov/api/views/4f3n-jbg2.json) · [Table 1a airports](https://data.transportation.gov/api/views/tfrh-tu9e.json)

## What was checked

- **15 observed markets.** Match Boston city-market ID 30721 with the opposite ID, independent of source direction. Retain only rows returned by the official Table 1 view for Q1 2024 and Q1 2025 and 500 to 999 nonstop miles. 28 source rows yielded 13 complete comparisons. Milwaukee lacks a Q1 2025 result and Louisville lacks a Q1 2024 result in the scoped snapshot. Both remain on hold, without a fabricated baseline or change.
- **Coverage across airport and carrier identifiers.** Table 1a supplied 96 airport-pair rows. Airport codes and IDs annotate market coverage and do not reweight the Table 1 fares. The Boston city-market grouping and carrier labels are traceable to small BTS TranStats lookup excerpts. Duplicate or changed IDs cannot silently join on city names, and missing or ambiguous carrier lookups are held. [BTS Aviation Support Tables](https://transtats.bts.gov/DatabaseInfo.asp?DB_URL=&QO_VQ=IMI)
- **Independent report checks.** Eight market-quarter rows for Boston-Atlanta, Boston-Chicago, Boston-Detroit and Boston-Raleigh/Durham were transcribed from the separately published quarterly PDF tables, then compared programmatically at the printed precision. All 72 fields matched. The recorded page numbers count from the cover. [Q1 2024 DOT PDF](https://www.transportation.gov/sites/dot.gov/files/2024-07/Domestic%20Airline%20Fares%20Consumer%20Report%202024_Q1.pdf) · [Q1 2025 DOT PDF](https://www.transportation.gov/sites/dot.gov/files/2025-07/Domestic%20Airline%20Fares%20Consumer%20Report%202025_Q1.pdf) · [Transcribed controls](data/pdf-spots.csv)
- **Saved spreadsheet checks.** Eight sheets separate summary, trends, carrier roles, airports, independent checks, source rows, lookups and provenance. Saved formula values were compared with an independent decimal calculation on 214 cells. Duplicate-route and changed-ID controls were applied after reimport and discarded. The workbook uses a dated public snapshot. It has no data connection or refresh macro.

Use same-quarter values to limit seasonality. Both quarters precede the Q3 2025 sampling transition. Each-way DOT fares stay in nominal USD. Distance normalization divides the unrounded market average by DOT's reported nonstop miles and multiplies by 100. Round only for display, so displayed fare subtraction can differ by a cent. The lowest-average-fare carrier generally has at least 10% of traffic, with a DOT exception. Baggage and other extras may differ. Two quarters and a bounded top-market view do not establish a route-wide trend, current availability or any amount a traveler can save. [BTS sample transition](https://data.bts.gov/stories/s/Air-Fares/gsyp-spgc) · [DOT fare definitions](https://www.transportation.gov/policy/aviation-policy/air-fare-information-consumers)

## Five-minute review

1. Open the memo and find Atlanta's two carrier gaps and the change in the lowest-fare carrier.
2. Open the workbook. In **Trends**, compare Atlanta's unrounded calculations and find Milwaukee and Louisville marked missing. In **Carrier roles**, look up DL, NK and B6.
3. Open **Airport scope** and find ATL with BOS, MHT and PVD. The DOT ID keys and source-line numbers point to the CSV evidence.
4. In **Checks**, pick the Q1 2025 Atlanta entry and compare it with the publicly linked DOT report on PDF page 17. The API amounts round to $238, $286 and $163, and the two carrier codes match.
5. Run the offline tests, which cover a duplicate period key, a changed city ID with the same name, missing carrier and duplicate lookup cases, an ambiguous airport pair and a wrong PDF control.

## Reproduce

Start with the checked-in public extracts. Python 3.10+ runs the audit and regression tests offline.

~~~text
python -B -m unittest -v
python -B analysis.py --output audit.json
~~~

For workbook authoring, use bundled Node and the configured @oai/artifact-tool package. Copy the builder and create its dependency link in your disposable working directory. Use an existing output directory. The builder exports, reopens and renders the workbook. For the memo use ReportLab and Poppler.

~~~text
node build-workbook.mjs audit.json output-directory
python -B make-memo.py audit.json output-directory/boston-fare-memo.pdf
pdftoppm -r 220 -png -singlefile output-directory/boston-fare-memo.pdf output-directory/dashboard
~~~

To rerun the public retrieval, `python -B retrieve.py raw-folder` makes six bounded official HTTPS requests. Use `python -B snapshot.py raw-folder refreshed-data-folder` with a separate existing output directory. Reconcile any provider revision against the pinned manifest and report checks before updating a workbook. The original unfiltered carrier and market lookup downloads, raw portal metadata and full DOT reports are omitted. Table 1 and Table 1a metadata identify the extracts as public-domain U.S. government data. The lookup files reproduce only factual identifiers and labels with attribution. [Exact queries, source URLs, timestamps and hashes](data/provenance.json) · [U.S. government works](https://www.usa.gov/government-works)

## Portfolio copy

My public-data airfare portfolio sample pairs 13 historical markets using official U.S. DOT IDs and holds two unmatched markets for review. The Excel analysis cross-checks eight market-quarter records against published reports and flags duplicate or changed IDs. The decision memo shows how a fictional travel team could choose a route for recurring, comparable fare monitoring.
