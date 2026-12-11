-- why: a weather day is exactly 240 rows, 24 distinct hours of ds for each city in core.city, nothing outside ds
with day_rows as (
    select city_id, ts_utc
    from stage.weather_hourly
    where ds = %(ds)s
),
hours_per_city as (
    select c.city_id, count(distinct d.ts_utc) filter (where d.ts_utc::date = %(ds)s) as found
    from core.city c
    left join day_rows d on d.city_id = c.city_id
    group by c.city_id
)
select 'city ' || city_id as rule, found, 24 as expected
from hours_per_city
where found <> 24
union all
select 'total_rows', count(*), 240
from day_rows
having count(*) <> 240
union all
select 'outside_ds', count(*), 0
from day_rows
where ts_utc is null or ts_utc::date <> %(ds)s
having count(*) > 0
