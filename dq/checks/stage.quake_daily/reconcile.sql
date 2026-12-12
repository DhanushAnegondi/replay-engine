-- why: the daily mart must equal the day recomputed from locked core; deleted events are not counted; a zero-event day has no mart row
with expected as (
    select
        ds,
        count(*)::integer as events,
        count(*) filter (where status = 'reviewed')::integer as reviewed_events,
        max(magnitude) as max_magnitude
    from core.quake_event
    where ds = %(ds)s and status <> 'deleted'
    group by ds
),
actual as (
    select ds, events, reviewed_events, max_magnitude
    from stage.quake_daily
    where ds = %(ds)s
),
only_in_mart as (
    select ds, events, reviewed_events, max_magnitude from actual
    except all
    select ds, events, reviewed_events, max_magnitude from expected
),
only_in_core as (
    select ds, events, reviewed_events, max_magnitude from expected
    except all
    select ds, events, reviewed_events, max_magnitude from actual
)
select 'mart_only' as side, ds, events, reviewed_events, max_magnitude
from only_in_mart
union all
select 'core_only', ds, events, reviewed_events, max_magnitude
from only_in_core
