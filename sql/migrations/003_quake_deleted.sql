alter table core.quake_event drop constraint quake_event_status_check;
alter table core.quake_event add constraint quake_event_status_check
    check (status in ('automatic', 'reviewed', 'deleted'));
alter table core.quake_event alter column mag_type drop not null;
alter table core.quake_event add constraint quake_event_mag_type_check
    check (mag_type is not null or status = 'deleted');
