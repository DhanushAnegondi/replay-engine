# D3 + D6: live API facts (USGS, Open-Meteo)

Run 2026-12-12 (03:52-03:55 UTC), trace: M5 drills, drill D3+D6, agent pipeline-maintainer. Calls made inside `airflow-scheduler` through `replay.sources` (`fetch_quakes`, `fetch_weather`, `sources.get`), so the project's own httpx client, timeouts (30 s, connect 10 s), 5-attempt retry and User-Agent `replay-engine/0.1 (open-source data engineering project)` were exercised. Warehouse access read-only (`conn.read_only = True`). No file under `data/raw` or any table was written. Bodies were kept only in the container's `/tmp/m5d3`.

HTTP call budget: 8 allowed, 8 used, sequential.

| # | Call | Purpose |
|---|---|---|
| 1, 2 | `fetch_quakes(2024-01-15)` x2, 3 s apart | D3a |
| 3, 4 | `fetch_weather(2024-01-15, 10 cities)` x2, 3 s apart | D3b |
| 5 | `starttime=endtime=2024-01-15T00:07:32.921` | D6 Q1 |
| 6 | `starttime=endtime=2024-01-15T00:07:32` | D6 Q2 |
| 7 | GET `https://earthquake.usgs.gov/fdsnws/event/1/` (official doc page) | D6 doc quotes |
| 8 | `starttime=2024-01-15T00:07:32` `endtime=2024-01-15T00:07:32.922` | D6 Q3 |

## Objective
Record what the two live APIs do on repeated identical requests (R21 premise: bodies differ only in `generationtime_ms` / `metadata.generated`), compare Open-Meteo to the stored raw file value for value, and re-check whether USGS `endtime` is inclusive and cut to whole seconds (T5 premise).

## Expected (written before running)
- D3a: two USGS bodies for 2024-01-15 with 66 events each; parsed event sets equal. Per R21 text, bodies may differ in `metadata.generated`; I expected a nonempty list of differing paths limited to `$.metadata.generated`.
- D3b: two Open-Meteo bodies with different sha256; the only differing JSON paths `$[i].generationtime_ms` for i in 0..9; hourly arrays equal; stored raw file (`d90fb536...`) differs from live only in `generationtime_ms`, hourly values equal.
- D6: per the plan, endtime is documented as inclusive and the audit reviewer reported USGS cuts endtime to whole seconds. Expected: Q1 (exact ms instant) returns the event if ms are honoured; Q2 (ms dropped) returns it only if the server compares at whole-second resolution; a window `[:32, :32.922]` returns the event at `:32.921` only if endtime keeps milliseconds.

## Commands
Common helper, then one script per step, all piped on stdin (sources kept in scratchpad `.../scratchpad/m5/`: `d3_common.py`, `d3a_usgs.py`, `d3b_om.py`, `d6.py`, `d6b.py`):
```
docker compose exec -T airflow-scheduler sh -c 'mkdir -p /tmp/m5d3_lib /tmp/m5d3 && cat > /tmp/m5d3_lib/d3_common.py' < d3_common.py
docker compose exec -T airflow-scheduler python - < d3a_usgs.py
docker compose exec -T airflow-scheduler python - < d3b_om.py
docker compose exec -T airflow-scheduler python - < d6.py
docker compose exec -T airflow-scheduler python - < d6b.py
```

## D3a: USGS 2024-01-15, twice, 3 s apart (`fetch_quakes`), exit 0
Params sent by `fetch_quakes`: `format=geojson, starttime=2024-01-15, endtime=2024-01-16, minmagnitude=2.5, orderby=time-asc, includedeleted=true`.
```
call usgs_1 at 03:52:50 bytes=47640 sha256=1070f6747c10403860e82546c38b9e0e8528e267811c58cb4d45a13ead48ebbd
call usgs_2 at 03:52:53 bytes=47640 sha256=1070f6747c10403860e82546c38b9e0e8528e267811c58cb4d45a13ead48ebbd
bodies_identical True
differing_json_paths 0
metadata1 {'generated': 1797047569000, 'title': 'USGS Earthquakes', 'status': 200, 'api': '2.9.0', 'count': 66}
metadata2 {'generated': 1797047569000, 'title': 'USGS Earthquakes', 'status': 200, 'api': '2.9.0', 'count': 66}
metadata.url https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&starttime=2024-01-15&endtime=2024-01-16&minmagnitude=2.5&orderby=time-asc&includedeleted=true
events 66 66
event_sets_equal(id,updated,status) True
features_equal_full True
status_counts {'reviewed': 65, 'automatic': 1}
```
Result: sha256 identical, 0 differing JSON paths, event sets equal (66 = 66; stored raw file `c89f120a` also holds 66 per M3.1). `metadata.generated` was the same in both calls (1797047569000), so it did not differ between two calls 3 s apart.

## D3b: Open-Meteo ERA5 2024-01-15, 10 cities, twice, 3 s apart (`fetch_weather`), exit 0
Params from `fetch_weather`: latitude/longitude comma lists from `core.city order by city_id`, `start_date=end_date=2024-01-15`, `hourly=temperature_2m,precipitation,wind_speed_10m,relative_humidity_2m`, `models=era5`, `timezone=UTC`.
```
cities 10
call om_1 at 03:53:02 bytes=12762 sha256=35f5758e263544ac0d2e08d09f7e5423fc5edc1e5452ac487d5d79dab18b51d7
call om_2 at 03:53:05 bytes=12762 sha256=86ccf5e5f6cf6574def7f36645e2158c634b6d9902aabd9702fc56d9cb171b9b
bodies_identical False
differing_json_paths 10
   $[0].generationtime_ms
   $[1].generationtime_ms
   $[2].generationtime_ms
   $[3].generationtime_ms
   $[4].generationtime_ms
   $[5].generationtime_ms
   $[6].generationtime_ms
   $[7].generationtime_ms
   $[8].generationtime_ms
   $[9].generationtime_ms
generationtime_ms [[0.06771087646484375, 0.05459785461425781, 0.053882598876953125, 0.0807046890258789, 0.08404254913330078, 0.0661611557006836, 0.07045269012451172, 0.049233436584472656, 0.05614757537841797, 0.080108642578125], [0.06413459777832031, 0.0457763671875, 0.045418739318847656, 0.058650970458984375, 0.04172325134277344, 0.054717063903808594, 0.043392181396484375, 0.041961669921875, 0.0845193862915039, 0.051140785217285156]]
hourly_equal_between_calls True
hourly_units_equal True
```
Stored raw file for the day (`raw.landed_file`, 1 row, read through `RawStore.read`, sha256 re-verified) against each live call:
```
stored_rows 1
stored sha256 d90fb536ad3037bec028bb2278901f8f170730b8ba282ad80599ec71bc0ae2f7 recomputed d90fb536ad3037bec028bb2278901f8f170730b8ba282ad80599ec71bc0ae2f7
stored_vs_call1: bodies_identical False differing_paths 10 ['$[*].generationtime_ms']
stored_vs_call1: hourly_equal True hourly_values_compared 1200
stored_vs_call1: generationtime_ms (stored,live) first3 [(0.06330013275146484, 0.06771087646484375), (0.048160552978515625, 0.05459785461425781), (0.04839897155761719, 0.053882598876953125)]
stored_vs_call2: bodies_identical False differing_paths 9 ['$[*].generationtime_ms']
stored_vs_call2: hourly_equal True hourly_values_compared 1200
stored_vs_call2: generationtime_ms (stored,live) first3 [(0.06330013275146484, 0.06413459777832031), (0.048160552978515625, 0.0457763671875), (0.04839897155761719, 0.045418739318847656)]
```
Result: the only differing path is `generationtime_ms` (10 of 10 between the two live calls; 10 against live call 1 and 9 against live call 2 when compared with the stored file, so one city's stored value equalled live call 2's; cause not investigated). Hourly values equal in all comparisons; `hourly_values_compared 1200` counts all 10 hourly arrays of 120 entries each, i.e. 10 cities x (time + 4 variables) x 24 hours, including the `time` array.

## D6: is USGS endtime inclusive, and is it cut to whole seconds?
Target event: `us7000lxxq`, M2.5, origin `time` 1705277252921 = 2024-01-15T00:07:32.921 UTC (from call 1; 66 of 66 events in that day have a nonzero ms part).
```
Q1_ms params starttime=endtime= 2024-01-15T00:07:32.921 bytes 345
  url_echo https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&minmagnitude=2.5&orderby=time-asc&includedeleted=true&starttime=2024-01-15T00%3A07%3A32.921&endtime=2024-01-15T00%3A07%3A32.921
  count 0 ids []
  times []
Q2_noms params starttime=endtime= 2024-01-15T00:07:32 bytes 337
  url_echo https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&minmagnitude=2.5&orderby=time-asc&includedeleted=true&starttime=2024-01-15T00%3A07%3A32&endtime=2024-01-15T00%3A07%3A32
  count 0 ids []
  times []
Q3 starttime=2024-01-15T00:07:32 endtime=2024-01-15T00:07:32.922
  url_echo https://earthquake.usgs.gov/fdsnws/event/1/query?format=geojson&minmagnitude=2.5&orderby=time-asc&includedeleted=true&starttime=2024-01-15T00%3A07%3A32&endtime=2024-01-15T00%3A07%3A32.922
  count 0 ids []
  times []
```
Result: neither query returned the event. Q3 is the discriminating one: the event at `:32.921` lies inside `[:32, :32.922]` if the millisecond part of endtime were honoured, and it was not returned. So the server does not honour milliseconds in endtime (consistent with truncation to whole seconds, so an endtime of `:32.922` behaves as `:32.000`). Q1 returning 0 is consistent with that too (the window collapses to the instant `:32.000`, before the event). The URL echo shows the milliseconds were sent and accepted without a 400.

Not established by these calls: whether a whole-second endtime is inclusive of an event at exactly that second. No event in the day sits on a whole second, and a scan of all 93 stored usgs raw files found 0 events with `time` equal to the next day's midnight and 0 within 1 s of it, so there is no offline evidence either. The inclusive reading rests on the documentation quote below. The 8-call budget was spent; a follow-up needs one call at a whole-second event time (for example, another day's event with `time % 1000 == 0`).

Implication for T5: truncation is confirmed live (Q3), so rejecting `endtime=...T23:59:59.999` stands. Inclusive endtime at whole seconds stays documented-only.

### Official documentation, fetched live (call 7)
Source: `https://earthquake.usgs.gov/fdsnws/event/1/` (36733 bytes, sha256 `67c2d5ac30a763d31da96239d80f88818478e7ad8d8fdca9b2b4d0857b9108aa`), parameters table, whitespace-normalised after tag stripping:
- endtime: `endtime String present time Limit to events on or before the specified end time. NOTE: All times use ISO8601 Date/Time format. Unless a timezone is specified, UTC is assumed.`
- starttime: `starttime String NOW - 30 days Limit to events on or after the specified start time. NOTE: All times use ISO8601 Date/Time format. Unless a timezone is specified, UTC is assumed.`
- includedeleted: `includedeleted Boolean, or "only" false Specify if deleted products and events should be included. The value only returns only deleted events. Deleted events otherwise return the HTTP status 409 Conflict . NOTE: Only supported by the csv and geojson formats, which include status .`

The page says nothing about fractional seconds in these parameter rows.

## Verdict
- D3a (USGS twice): PASS on determinism, but the expectation was wrong in one detail. Bodies byte-identical, 0 differing paths, `metadata.generated` equal across calls 3 s apart (likely a cached response; unverified). R21's text "differ per call only in generationtime_ms / metadata.generated" holds for Open-Meteo only; USGS showed no difference in this run.
- D3b (Open-Meteo twice + stored): PASS. Only `generationtime_ms` differs; hourly equal (1200 compared values).
- D6: PARTIAL. Millisecond truncation of endtime confirmed (Q3); inclusiveness at a whole second not verified live, doc says "on or before".

## Unexpected
- USGS bodies were identical, including `metadata.generated`; the expectation of a differing `metadata.generated` was not met. The plan's D3 line ("the `generationtime_ms` and `metadata.generated` diffs") should read as Open-Meteo only, or be re-run at a longer gap.
- Against the stored file, live call 2 differed in 9 `generationtime_ms` paths, not 10: one city's value was identical. Timing jitter, not a data difference; not investigated further.
- No bug in `src/` found; nothing fixed.

## D6 closed by the lead (2026-12-12, 2 live calls through the scheduler container, project User-Agent)

Event `us6000m0wa`, origin exactly `2024-01-01T01:05:25` (time % 1000 == 0, found in the stored usgs raw files):

```
start=2024-01-01T01:05:00 end=2024-01-01T01:05:25 -> 200 found=True ids=['us6000m0wa']
start=2024-01-01T01:05:25 end=2024-01-01T01:05:59 -> 200 found=True ids=['us6000m0wa']
```

Verdict: USGS `endtime` and `starttime` are both inclusive at whole seconds, and (drill above) fractional
seconds are cut. So `[ds, ds+1]` can return an event at exactly next midnight; T5's end-exclusive filter in
`QuakeJob.stage` is needed and correct. D6 PASS.
