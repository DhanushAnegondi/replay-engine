-- why: the daily mart must equal the day recomputed from locked core, row for row and column for column
with expected as (
    select
        ds,
        city_id,
        count(*)::smallint as hours,
        min(temperature_2m) as temp_min,
        max(temperature_2m) as temp_max,
        round(avg(temperature_2m), 2) as temp_mean,
        sum(precipitation) as precip_sum,
        max(wind_speed_10m) as wind_max
    from core.weather_hourly
    where ds = %(ds)s
    group by ds, city_id
),
actual as (
    select ds, city_id, hours, temp_min, temp_max, temp_mean, precip_sum, wind_max
    from stage.weather_daily
    where ds = %(ds)s
),
only_in_mart as (
    select ds, city_id, hours, temp_min, temp_max, temp_mean, precip_sum, wind_max from actual
    except all
    select ds, city_id, hours, temp_min, temp_max, temp_mean, precip_sum, wind_max from expected
),
only_in_core as (
    select ds, city_id, hours, temp_min, temp_max, temp_mean, precip_sum, wind_max from expected
    except all
    select ds, city_id, hours, temp_min, temp_max, temp_mean, precip_sum, wind_max from actual
)
select 'mart_only' as side, ds, city_id, hours, temp_min, temp_max, temp_mean, precip_sum, wind_max
from only_in_mart
union all
select 'core_only', ds, city_id, hours, temp_min, temp_max, temp_mean, precip_sum, wind_max
from only_in_core
