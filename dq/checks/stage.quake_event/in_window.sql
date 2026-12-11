-- why: a quake belongs to the day it originated, so origin must fall in [ds, ds + 1)
select event_id, origin_ts_utc
from stage.quake_event
where ds = %(ds)s
  and (origin_ts_utc < %(ds)s::date or origin_ts_utc >= %(ds)s::date + 1)
