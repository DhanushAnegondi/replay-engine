-- why: the daily mart must hold one row per city in locked core for ds and the same total precipitation
with core_day as (
    select count(distinct city_id) as cities, coalesce(sum(precipitation), 0) as precip
    from core.weather_hourly
    where ds = %(ds)s
),
mart_day as (
    select count(*) as cities, coalesce(sum(precip_sum), 0) as precip
    from stage.weather_daily
    where ds = %(ds)s
)
select 'cities' as rule, m.cities as found, c.cities as expected
from mart_day m, core_day c
where m.cities <> c.cities
union all
select 'precip_sum', m.precip, c.precip
from mart_day m, core_day c
where m.precip <> c.precip
