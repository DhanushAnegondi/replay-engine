-- why: physical bounds from core's check constraints: temp -90..60, precipitation and wind >= 0, humidity 0..100
select city_id, ts_utc, temperature_2m, precipitation, wind_speed_10m, relative_humidity_2m
from stage.weather_hourly
where ds = %(ds)s
  and (temperature_2m not between -90 and 60
       or precipitation < 0
       or wind_speed_10m < 0
       or relative_humidity_2m not between 0 and 100)
