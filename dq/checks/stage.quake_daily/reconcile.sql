-- why: the daily mart's event count must equal the quakes in locked core for ds; a zero-event day has no mart row
with core_day as (
    select count(*) as events
    from core.quake_event
    where ds = %(ds)s
),
mart_day as (
    select coalesce(sum(events), 0) as events
    from stage.quake_daily
    where ds = %(ds)s
)
select 'events' as rule, m.events as found, c.events as expected
from mart_day m, core_day c
where m.events <> c.events
