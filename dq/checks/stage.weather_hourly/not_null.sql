-- why: core.weather_hourly requires every column, and a null means the archive was not ready or its schema drifted
select city_id, ts_utc
from stage.weather_hourly
where ds = %(ds)s
  and (city_id is null or ts_utc is null or temperature_2m is null or precipitation is null
       or wind_speed_10m is null or relative_humidity_2m is null)
