-- why: core.quake_event requires every field but place, magnitude within -2..10, status automatic or reviewed
select event_id, magnitude, status
from stage.quake_event
where ds = %(ds)s
  and (origin_ts_utc is null or magnitude is null or mag_type is null or latitude is null
       or longitude is null or depth_km is null or status is null
       or magnitude not between -2 and 10
       or status not in ('automatic', 'reviewed'))
