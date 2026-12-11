with days as (
    select d::date as ds from generate_series(date '2024-01-01', date '2024-03-31', interval '1 day') d
), per_day as (
    select 'core.weather_hourly' as table_name, ds, h.row_count, h.hash from days, ops.weather_hourly_hash(ds) h
    union all
    select 'core.quake_event', ds, h.row_count, h.hash from days, ops.quake_event_hash(ds) h
    union all
    select 'mart.weather_daily', ds, h.row_count, h.hash from days, ops.weather_daily_hash(ds) h
    union all
    select 'mart.quake_daily', ds, h.row_count, h.hash from days, ops.quake_daily_hash(ds) h
)
select table_name,
       count(*) filter (where row_count > 0) as days_with_rows,
       sum(row_count) as rows,
       encode(sha256(convert_to(string_agg(hash, ',' order by ds), 'UTF8')), 'hex') as snapshot_hash
from per_day
group by table_name
order by table_name;
