-- why: core.quake_event requires every field but place (and mag_type on a deleted event), magnitude within -2..10, lat/lon on the globe, status automatic, reviewed or deleted
select event_id, magnitude, status
from stage.quake_event
where ds = %(ds)s
  and (origin_ts_utc is null or magnitude is null or (mag_type is null and status is distinct from 'deleted') or latitude is null
       or longitude is null or depth_km is null or status is null
       or magnitude not between -2 and 10
       or latitude not between -90 and 90
       or longitude not between -180 and 180
       or status not in ('automatic', 'reviewed', 'deleted'))
