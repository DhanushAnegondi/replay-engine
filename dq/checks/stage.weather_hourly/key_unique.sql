-- why: (city_id, ts_utc) is core's primary key, so a repeated key would fail the publish
select city_id, ts_utc, count(*) as copies
from stage.weather_hourly
where ds = %(ds)s
group by city_id, ts_utc
having count(*) > 1
