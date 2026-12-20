import assert from "node:assert/strict";
import * as fs from "node:fs/promises";
import { join } from "node:path";
import { FileBlob, SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const [, , auditPath, out] = process.argv;
const data = JSON.parse(await fs.readFile(auditPath, "utf8"));
const book = Workbook.create({ defaultFont: "Helvetica Neue" });
const sheets = {};
for (const name of ["Overview", "Trends", "Carrier roles", "Airport scope", "Checks", "Fare rows", "Lookups", "Sources"]) {
  sheets[name] = book.worksheets.add(name);
}

const navy = "#183451";
const ink = "#172B3D";
const pale = "#EEF3F8";
const faint = "#F7F9FB";
const green = "#1E5E4F";
const money = '"$"#,##0.00;("$"#,##0.00)';
const signedMoney = '+ "$"#,##0.00;("$"#,##0.00);"$"0.00';
const pct = "0.0%;(0.0%);0.0%";
const intFmt = "#,##0";
const measure = (s, a, numberFormat) => s.getRange(a).setNumberFormat(numberFormat);
const center = (s, cols, start, end) => {
  for (const col of cols) s.getRange(col + start + ":" + col + end).format.horizontalAlignment = "center";
};
const column = index => {
  let result = "";
  for (let n = index + 1; n > 0; n = Math.floor((n - 1) / 26)) {
    result = String.fromCharCode(65 + (n - 1) % 26) + result;
  }
  return result;
};
const formula = (s, a, value) => s.getRange(a).formulas = [[value]];
const value = (s, a, item) => s.getRange(a).values = [[item]];

function section(s, title, last, lastRow, widths) {
  s.showGridLines = false;
  s.getRange("A1:A" + lastRow).format.columnWidth = 2;
  s.getRange("B2:" + last + lastRow).format.font = { name: "Helvetica Neue", size: 10, color: ink };
  s.getRange("B2:" + last + lastRow).format.verticalAlignment = "center";
  s.getRange("B2:" + last + lastRow).format.rowHeight = 16;
  for (let i = 0; i < widths.length; i++) {
    const label = column(i + 1);
    s.getRange(label + "1:" + label + lastRow).format.columnWidth = widths[i];
  }
  value(s, "B2", title);
  s.getRange("B2").format.font = { name: "Helvetica Neue", size: 14, color: navy, bold: true };
  s.getRange("B2:" + last + "2").format.borders = { bottom: { style: "thin", color: "#C1CDDA" } };
  value(s, "B3", s.name);
  s.getRange("B3").format.font = { name: "Helvetica Neue", size: 10, color: "#41617B" };
}

function header(s, row, columns) {
  value(s, "A" + row, "x");
  s.getRange("A" + row).format.font.color = "#A4ADB8";
  const end = column(columns.length);
  const cells = s.getRange("B" + row + ":" + end + row);
  cells.values = [columns];
  cells.format = {
    fill: navy, font: { name: "Helvetica Neue", size: 10, color: "#FFFFFF", bold: true },
    horizontalAlignment: "center", verticalAlignment: "center", wrapText: true, rowHeight: 28,
  };
}

function stripes(s, firstRow, lastRow, lastCol) {
  for (let r = firstRow + 1; r <= lastRow; r += 2) s.getRange("B" + r + ":" + lastCol + r).format.fill = faint;
}

function hint(s, a, text) {
  value(s, a, text);
  s.getRange(a).format.font = { name: "Helvetica Neue", size: 10, italic: true, color: "#516779" };
}

const fare = sheets["Fare rows"];
const fareCols = [
  "CSV line", "Year", "Quarter", "City ID 1", "City ID 2", "Source city 1", "Source city 2",
  "Nonstop miles", "Trips/day", "Market fare", "Largest code", "Largest share", "Largest fare",
  "Low fare code", "Low fare share", "Low avg fare", "DOT flag", "Canonical period key",
];
const rawEnd = data.raw.fares.length + 6;
section(fare, "DOT city-pair source rows", "S", rawEnd, [9,8,8,10,10,33,33,10,11,12,10,12,12,10,12,12,9,25]);
header(fare, 6, fareCols);
const rawKeys = ["year","quarter","citymarketid_1","citymarketid_2","city1","city2","nsmiles","passengers",
  "fare","carrier_lg","large_ms","fare_lg","carrier_low","lf_ms","fare_low","table_1_flag"];
const textFields = new Set(["city1","city2","carrier_lg","carrier_low"]);
fare.getRange("B7:R" + rawEnd).values = data.raw.fares.map((row, i) => [
  i+2, ...rawKeys.map(key => textFields.has(key) ? row[key] : row[key] === "" ? null : Number(row[key])),
]);
for (let r = 7; r <= rawEnd; r++) formula(fare, "S" + r, '=C' + r + '&":"&MIN(E' + r + ',F' + r + ')&":"&MAX(E' + r + ',F' + r + ')');
for (const col of ["K","N","Q"]) measure(fare, col + "7:" + col + rawEnd, money);
for (const col of ["M","P"]) measure(fare, col + "7:" + col + rawEnd, pct);
measure(fare, "J7:J" + rawEnd, "#,##0.0");
stripes(fare, 7, rawEnd, "S");
hint(fare, "B5", "Unrounded numeric inputs. CSV line refers to data/fares.csv.");
center(fare, ["B","C","D","E","F","L","O"], 7, rawEnd);
fare.freezePanes.freezeRows(6);

const look = sheets.Lookups;
section(look, "BTS market and carrier identifiers", "G", 24, [12,44,4,4,12,45]);
header(look, 6, ["City market ID", "Lookup label", "", "", "Carrier code", "Lookup label"]);
look.getRange("B7:C" + (data.raw.markets.length + 6)).values = data.raw.markets.map(row => [Number(row.Code), row.Description]);
look.getRange("F7:G" + (data.raw.carriers.length + 6)).values = data.raw.carriers.map(row => [row.Code, row.Description]);
center(look, ["B","F"], 7, 22);
hint(look, "B5", "Joins use identifiers. Names describe the matched IDs.");

const trends = sheets.Trends;
const trendEnd = data.markets.length + 6;
section(trends, "Comparable city markets", "S", trendEnd, [19,10,11,11,11,11,12,12,10,10,9,9,18,9,9,9,9,12]);
header(trends, 6, ["Destination","DOT city ID","Q1 2024 fare","Q1 2025 fare","Change USD","Change %",
  "2024 USD / 100 mi","2025 USD / 100 mi","2024 trips/day","2025 trips/day","Miles 2024","Miles 2025",
  "Comparison","2024 rows","2025 rows","2024 index","2025 index","Monitor screen"]);
hint(trends, "B5", "Each-way historical USD. Changes use unrounded fares. Held rows lack a comparable pair.");
const keyRange = "'Fare rows'!$S$7:$S$" + rawEnd;
const cityRange = "Lookups!$B$7:$B$" + (data.raw.markets.length + 6);
const carrierRange = "Lookups!$F$7:$F$" + (data.raw.carriers.length + 6);
const lookupRaw = (col, index) => "INDEX('Fare rows'!$" + col + "$7:$" + col + "$" + rawEnd + "," + index + ")";
const rowByMarket = new Map();
data.markets.forEach((market, i) => {
  const r = i + 7;
  rowByMarket.set(market.market_id, r);
  trends.getRange("B" + r + ":C" + r).values = [[market.place, Number(market.market_id)]];
  function key(year) {
    return '"' + year + ':"&MIN(30721,$C' + r + ')&":"&MAX(30721,$C' + r + ')';
  }
  formula(trends, "O" + r, "=COUNTIF(" + keyRange + "," + key(2024) + ")");
  formula(trends, "P" + r, "=COUNTIF(" + keyRange + "," + key(2025) + ")");
  formula(trends, "Q" + r, '=IF(O' + r + '=1,MATCH(' + key(2024) + ',' + keyRange + ',0),"")');
  formula(trends, "R" + r, '=IF(P' + r + '=1,MATCH(' + key(2025) + ',' + keyRange + ',0),"")');
  for (const [target, source, iCol] of [["D","K","Q"],["E","K","R"],["J","J","Q"],["K","J","R"],["L","I","Q"],["M","I","R"]]) {
    const index = "$" + iCol + r;
    formula(trends, target + r, '=IF(' + index + '="","",' + lookupRaw(source,index) + ')');
  }
  const carrierChecks = ["L","O"].flatMap(col => ["Q","R"].map(index =>
    "COUNTIF(" + carrierRange + "," + lookupRaw(col, "$" + index + r) + ")<>1"));
  formula(trends, "N" + r, '=IF(O' + r + '=0,"Missing 2024",IF(P' + r + '=0,"Missing 2025",IF(OR(O' + r +
    '<>1,P' + r + '<>1),"Duplicate key",IF(COUNTIF(' + cityRange + ',$C' + r + ')<>1,"Market ID unresolved",IF(OR(' +
    carrierChecks.join(",") + '),"Carrier unresolved",IF(OR(L' + r + '<>M' + r + ',D' + r + '<=0,E' + r + '<=0),"Measure mismatch","Compare"))))))');
  const gaps = ["Q","R"].map(col =>
    lookupRaw("N", "$" + col + r) + "-" + lookupRaw("Q", "$" + col + r) + ">=50");
  formula(trends, "S" + r, '=IF(N' + r + '="Compare",IF(AND(J' + r + '>=1000,K' + r + '>=1000,' +
    gaps.join(",") + '),"Qualifies",""),"")');
  for (const [target, fn] of [
    ["F","E" + r + "-D" + r], ["G","E" + r + "/D" + r + "-1"], ["H","D" + r + "*100/L" + r], ["I","E" + r + "*100/M" + r],
  ]) formula(trends, target + r, '=IF($N' + r + '="Compare",' + fn + ',"")');
});
for (const col of ["D","E","H","I"]) measure(trends, col + "7:" + col + trendEnd, money);
measure(trends, "F7:F" + trendEnd, signedMoney);
measure(trends, "G7:G" + trendEnd, pct);
measure(trends, "J7:M" + trendEnd, intFmt);
stripes(trends, 7, trendEnd, "S");
center(trends, ["C","O","P","Q","R","S"], 7, trendEnd);
trends.getRange("N7:N" + trendEnd).conditionalFormats.addCustom('=$N7<>"Compare"', { fill: "#FFF0D2", font: { color: "#774400" } });
trends.freezePanes.freezeRows(6);

const roles = sheets["Carrier roles"];
const roleEnd = data.raw.fares.length + 6;
section(roles, "Largest-share and lowest-fare carriers", "M", roleEnd, [10,18,10,11,11,12,11,11,12,13,15,11]);
header(roles, 6, ["Q1 year","Destination","City ID","Largest code","Largest share","Largest fare","Low fare code",
  "Low share","Low avg fare","Fare gap USD","Carrier roles","Fare CSV line"]);
hint(roles, "B5", "Largest share minus lowest-fare carrier average. Carrier names keyed in Lookups.");
const roleByRoute = new Map();
data.raw.fares.forEach((raw, i) => {
  const r = i + 7;
  const id = raw.citymarketid_1 === "30721" ? raw.citymarketid_2 : raw.citymarketid_1;
  roleByRoute.set(id + ":" + raw.year, r);
  value(roles, "C" + r, data.markets.find(x => x.market_id === id).place);
  for (const [target, source] of [["B","C"],["E","L"],["F","M"],["G","N"],["H","O"],["I","P"],["J","Q"],["M","B"]]) {
    formula(roles, target + r, "='Fare rows'!" + source + r);
  }
  formula(roles, "D" + r, "=IF('Fare rows'!E" + r + "=30721,'Fare rows'!F" + r + ",'Fare rows'!E" + r + ")");
  formula(roles, "K" + r, "=G" + r + "-J" + r);
  formula(roles, "L" + r, '=IF(E' + r + '=H' + r + ',"Same","Different")');
});
for (const col of ["F","I"]) measure(roles, col + "7:" + col + roleEnd, pct);
for (const col of ["G","J","K"]) measure(roles, col + "7:" + col + roleEnd, money);
stripes(roles, 7, roleEnd, "M");
center(roles, ["B","D","E","H","L","M"], 7, roleEnd);

const airports = sheets["Airport scope"];
const airEnd = data.raw.airports.length + 6;
section(airports, "Airport combinations in the DOT airport-pair table", "L", airEnd, [9,8,8,11,11,11,11,11,11,12,12]);
header(airports, 6, ["CSV line","Year","Quarter","City ID 1","City ID 2","Airport ID 1","Airport ID 2","Airport 1","Airport 2","Nonstop miles","Trips/day"]);
hint(airports, "B5", "Coverage crosswalk only. These airport-pair rows do not determine the market averages.");
airports.getRange("B7:L" + airEnd).values = data.raw.airports.map((row, i) => [
  i+2,...["year","quarter","citymarketid_1","citymarketid_2","airportid_1","airportid_2"].map(k => Number(row[k])),
  row.airport_1,row.airport_2,Number(row.nsmiles),Number(row.passengers),
]);
measure(airports, "L7:L" + airEnd, "#,##0.0");
stripes(airports, 7, airEnd, "L");
center(airports, ["C","D","E","F","G","H","I","J"], 7, airEnd);
airports.freezePanes.freezeRows(6);

const checks = sheets.Checks;
section(checks, "Comparison coverage and independent controls", "H", 42, [19,11,18,18,17,17,42]);
header(checks, 6, ["Destination","City ID","2024 source line","2025 source line","2024 airport pairs","2025 airport pairs","Independent disposition"]);
hint(checks, "B5", "Held routes retain their source lines and missing periods.");
checks.getRange("B7:H" + trendEnd).values = data.markets.map(row => [
  row.place, Number(row.market_id), row.source_lines["2024"].join(", ") || "Absent",
  row.source_lines["2025"].join(", ") || "Absent", row.airports["2024"].pax_pairs,
  row.airports["2025"].pax_pairs, row.reasons.length ? "Missing one quarter in the scoped view" : "Matched by city-market IDs",
]);
stripes(checks, 7, trendEnd, "H");
center(checks, ["C","D","E","F","G"], 7, trendEnd);
header(checks, 26, ["PDF spot","Q1 year","PDF file page","API fare, rounded","PDF fare","Fare check","Matched spot fields"]);
data.raw.spots.forEach((spot, i) => {
  const r = i + 27;
  const row = roleByRoute.get(spot.market_id + ":" + spot.year);
  value(checks, "B" + r, data.markets.find(m => m.market_id === spot.market_id).place);
  value(checks, "C" + r, Number(spot.year)); value(checks, "D" + r, Number(spot.pdf_page));
  formula(checks, "E" + r, "=ROUND('Fare rows'!K" + row + ",0)");
  value(checks, "F" + r, Number(spot.market_fare));
  const raw = col => "'Fare rows'!" + col + row;
  const exact = [
    raw("I") + "=" + spot.distance, "ROUND(" + raw("J") + ",0)=" + spot.pax,
    "E" + r + "=F" + r, raw("L") + '="' + spot.large + '"', "ROUND(" + raw("M") + "*100,0)=" + spot.large_share_pct,
    "ROUND(" + raw("N") + ",0)=" + spot.large_fare, raw("O") + '="' + spot.low + '"',
    "ROUND(" + raw("P") + "*100,0)=" + spot.low_share_pct, "ROUND(" + raw("Q") + ",0)=" + spot.low_fare,
  ];
  formula(checks, "H" + r, "=" + exact.map(check => "IF(" + check + ",1,0)").join("+"));
  formula(checks, "G" + r, '=IF(H' + r + '=9,"Match","Review")');
});
center(checks, ["C","D","E","F","G","H"], 27, 34);
hint(checks, "B37", "PDF check covers distance, trips, market fare and each carrier's code, share and fare.");

const overview = sheets.Overview;
section(overview, "Boston-area airfare audit", "H", 32, [20,14,14,14,15,15,26]);
hint(overview, "B5", "Q1 2024 and Q1 2025. Historical each-way USD for 500 to 999 nonstop miles.");
header(overview, 7, ["Paired markets","Held","DOT PDF spots","Matched fields","Monitor routes","", "Scope"]);
formula(overview, "B8", '=COUNTIF(Trends!$N$7:$N$' + trendEnd + ',"Compare")');
formula(overview, "C8", "=COUNTA(Trends!$C$7:$C$" + trendEnd + ")-B8");
formula(overview, "D8", '=COUNTIF(Checks!G27:G34,"Match")');
formula(overview, "E8", "=SUM(Checks!H27:H34)");
formula(overview, "F8", '=COUNTIF(Trends!$S$7:$S$' + trendEnd + ',"Qualifies")');
value(overview, "H8", "Boston-area city markets");
overview.getRange("B8:H8").format = {
  fill: pale, font: { name: "Helvetica Neue", size: 12, bold: true, color: green }, rowHeight: 22,
};
header(overview, 12, ["Monitor segment","Q1 2024 fare","Q1 2025 fare","Change %","2024 fare gap","2025 fare gap","Boston-area airports"]);
const pri = data.markets.find(row => row.market_id === data.priority_market_id);
const priRow = rowByMarket.get(pri.market_id);
value(overview, "B13", "Boston - " + pri.place);
for (const [t, s] of [["C","D"],["D","E"],["E","G"]]) formula(overview, t + "13", "=Trends!" + s + priRow);
formula(overview, "F13", "='Carrier roles'!K" + roleByRoute.get(pri.market_id + ":2024"));
formula(overview, "G13", "='Carrier roles'!K" + roleByRoute.get(pri.market_id + ":2025"));
value(overview, "H13", pri.airports["2025"].boston.join(", "));
for (const col of ["C","D","F","G"]) measure(overview, col + "13", money);
measure(overview, "E13", pct);
hint(overview, "B15", "Screen requires at least 1,000 trips/day and a USD 50 carrier gap in each quarter.");
hint(overview, "B16", "Pilot the BOS-ATL airport pair separately. Match cabin, stop count, departure window and required fees.");
header(overview, 19, ["Matched destination","Q1 2024 fare","Q1 2025 fare","Change %","2025 USD / 100 mi","2025 trips/day","2025 carrier roles"]);
const ranked = data.markets.filter(row => row.status === "Compare")
  .sort((a,b) => b.periods["2025"].pax - a.periods["2025"].pax).slice(0,6);
ranked.forEach((market, i) => {
  const r = i + 20;
  const from = rowByMarket.get(market.market_id);
  value(overview, "B" + r, market.place);
  for (const [t,s] of [["C","D"],["D","E"],["E","G"],["F","I"],["G","K"]]) {
    formula(overview, t + r, "=Trends!" + s + from);
  }
  const role = roleByRoute.get(market.market_id + ":2025");
  formula(overview, "H" + r, "='Carrier roles'!E" + role + '&" / "&' + "'Carrier roles'!H" + role);
});
stripes(overview, 20, 25, "H");
center(overview, ["H"], 8, 25);
for (const col of ["C","D","F"]) measure(overview, col + "20:" + col + "25", money);
measure(overview, "E20:E25", pct);
measure(overview, "G20:G25", intFmt);
hint(overview, "B27", "Shown by Q1 2025 volume. Carrier roles are largest share / lowest average fare.");
hint(overview, "B28", "Dollar and percent changes use unrounded figures. The linked Sources tab records retrieval and usage terms.");

const sources = sheets.Sources;
section(sources, "Source register and comparison rules", "E", 26, [34,19,52,52]);
header(sources, 6, ["Source","Retrieved","Role and rights","Source reference"]);
const records = data.provenance.sources.map((record, i) => [
  ["DOT Table 1 city-pair fares","DOT Table 1a airport-pair rows","BTS city lookup","BTS carrier lookup"][i],
  record.retrieved_on, record.rights,
  [data.provenance.metadata.table_1,data.provenance.metadata.table_1a,data.provenance.metadata.bts_lookups,
    record.url][i],
]);
for (const [year,url] of Object.entries(data.provenance.pdf_spot_check_urls)) {
  records.push(["DOT report Q1 " + year,"2026-12-20","Verification reference. Full PDF excluded.",url]);
}
records.push(["DOT fare definitions","2026-12-20","Each-way nominal USD and lowest-fare eligibility.",data.provenance.metadata.method]);
records.push(["BTS sample methodology","2026-12-20","Same-quarter sample predates Q3 2025 survey transition.",data.provenance.metadata.sample_transition]);
records.forEach(([name, date, role, url], i) => {
  const r = i+7;
  sources.getRange("B" + r + ":D" + r).values = [[name,date,role]];
  formula(sources, "E" + r, '=HYPERLINK("' + url + '","' + name + '")');
  sources.getRange("E" + r).format.font = { name: "Helvetica Neue", size: 10, underline: "single", color: "#22598A" };
});
hint(sources, "B17", "Exact API queries, snapshot hashes and UTC download times are in data/provenance.json.");
hint(sources, "B19", "Markets may include multiple airports and connecting itineraries. Airport scope is descriptive.");
hint(sources, "B20", "The sampled passenger averages are historical estimates. Fare terms and ancillary fees vary.");
hint(sources, "B21", "No live fares or implied savings. Compare identical itinerary terms in any future market check.");

book.recalculate();
const filename = join(out, "boston-airfare-audit.xlsx");
await (await SpreadsheetFile.exportXlsx(book)).save(filename);
const reopened = await SpreadsheetFile.importXlsx(await FileBlob.load(filename));
reopened.recalculate();
function cell(s, addr) { return reopened.worksheets.getItem(s).getRange(addr).values[0][0]; }
function approximately(a, b, tolerance, message) {
  assert.equal(typeof a, "number", message);
  assert.ok(Math.abs(a - b) < tolerance, message + ": " + a + " / " + b);
}
let fields = 0;
for (const record of data.markets) {
  const r = rowByMarket.get(record.market_id);
  const found = cell("Trends", "N" + r);
  if (record.status === "Hold") {
    assert.ok(found.startsWith("Missing"), record.market_id + " held status: " + found);
    assert.ok([null,""].includes(cell("Trends","F" + r)));
    continue;
  }
  assert.equal(found, "Compare");
  for (const [col, expected, tolerance] of [
    ["D",record.periods["2024"].average,0.00501],["E",record.periods["2025"].average,0.00501],
    ["F",record.metrics.change_usd,0.00501],["G",record.metrics.change_ratio,1e-12],
    ["H",record.periods["2024"].per_100,0.00501],["I",record.periods["2025"].per_100,0.00501],
    ["J",record.periods["2024"].pax,1e-9],["K",record.periods["2025"].pax,1e-9],
    ["L",record.periods["2024"].miles,1e-12],["M",record.periods["2025"].miles,1e-12],
  ]) {
    approximately(cell("Trends", col + r), expected, tolerance, record.market_id + " " + col);
    fields++;
  }
}
for (const record of data.markets) for (const [year, historical] of Object.entries(record.periods)) {
  const row = roleByRoute.get(record.market_id + ":" + year);
  assert.equal(cell("Carrier roles","E"+row), historical.lg);
  assert.equal(cell("Carrier roles","H"+row), historical.low);
  approximately(cell("Carrier roles","K"+row), historical.gap, 0.00501, "Carrier spread");
  fields += 3;
}
assert.equal(cell("Overview","B8"), data.pair_count);
assert.equal(cell("Overview","C8"), data.hold_count);
assert.equal(cell("Overview","D8"), data.pdf_spots.length);
assert.equal(cell("Overview","E8"), data.pdf_fields);
assert.equal(cell("Overview","F8"), data.screen_count);
assert.ok(reopened.worksheets.getItem("Sources").getRange("E7").formulas[0][0].includes(data.provenance.metadata.table_1));
const status = await reopened.inspect({kind:"match", searchTerm:"#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!",
  options:{useRegex:true,maxResults:100},summary:"Saved formula-error scan"});
const errorRecords = status.ndjson.split("\n").filter(line => line.trim()).map(line => JSON.parse(line));
assert.ok(!errorRecords.some(r => r.kind === "match" || r.kind === "cellMatch"), status.ndjson);

for (const [name, range] of Object.entries({
  Overview:"A1:H29", Trends:"A1:I12", "Carrier roles":"A1:M13", "Airport scope":"A1:L13",
  Checks:"A1:H38", "Fare rows":"A1:K12", Lookups:"A1:G18", Sources:"A1:E22",
})) {
  const png = await reopened.render({sheetName:name, range, scale:1.5, format:"png"});
  await fs.writeFile(join(out, name.toLowerCase().replaceAll(" ","-") + "-sheet.png"), new Uint8Array(await png.arrayBuffer()));
}
const rawSheet = reopened.worksheets.getItem("Fare rows");
const old = cell("Fare rows","E7");
assert.equal(old,30397);
value(rawSheet,"E7",39999);
reopened.recalculate();
assert.equal(cell("Trends","N" + priRow),"Missing 2024");
assert.equal(cell("Overview","F8"),0);
value(rawSheet,"E7",old);
assert.equal(cell("Fare rows","F8"),30647);
value(rawSheet,"F8",30397);
reopened.recalculate();
assert.equal(cell("Trends","N" + priRow),"Duplicate key");
value(rawSheet,"F8",30647);
reopened.recalculate();
assert.equal(cell("Trends","N" + priRow),"Compare");
assert.equal(cell("Overview","F8"),1);
await fs.writeFile(join(out,"workbook-checks.json"),JSON.stringify({
  matched_markets:data.pair_count, held_markets:data.hold_count, calculated_cell_controls:fields,
  pdf_controls:data.pdf_fields, bound_formula_error_scan:status.ndjson, checked_worksheets:Object.keys(sheets),
  counterfactuals:["Same title, changed market ID holds", "Duplicate period key holds", "Restored key resumes comparison"],
  engine:"Artifact Tool authorship, recalc and saved XLSX reimport",
},null,2)+"\n");
console.log(JSON.stringify({fields, sheets:Object.keys(sheets).length, pdf_fields:data.pdf_fields}));
