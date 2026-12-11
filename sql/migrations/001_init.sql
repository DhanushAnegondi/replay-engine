create schema if not exists raw;
create schema if not exists stage;
create schema if not exists core;
create schema if not exists mart;
create schema if not exists ops;

create table raw.landed_file (
    source      text        not null check (source in ('open_meteo', 'usgs')),
    ds          date        not null,
    sha256      char(64)    not null,
    path        text        not null,
    bytes_gz    integer     not null check (bytes_gz > 0),
    landed_at   timestamptz not null default now(),
    primary key (source, ds, sha256)
);

create table core.city (
    city_id      smallint     primary key,
    name         text         not null unique,
    country_code char(2)      not null,
    latitude     numeric(7,4) not null check (latitude between -90 and 90),
    longitude    numeric(7,4) not null check (longitude between -180 and 180)
);

insert into core.city (city_id, name, country_code, latitude, longitude) values
    (1,  'Tokyo',       'JP',  35.6895,  139.6917),
    (2,  'Delhi',       'IN',  28.6139,   77.2090),
    (3,  'Sao Paulo',   'BR', -23.5505,  -46.6333),
    (4,  'Lagos',       'NG',   6.5244,    3.3792),
    (5,  'London',      'GB',  51.5074,   -0.1278),
    (6,  'New York',    'US',  40.7128,  -74.0060),
    (7,  'Sydney',      'AU', -33.8688,  151.2093),
    (8,  'Cairo',       'EG',  30.0444,   31.2357),
    (9,  'Mexico City', 'MX',  19.4326,  -99.1332),
    (10, 'Reykjavik',   'IS',  64.1466,  -21.9426);

create table stage.weather_hourly (
    ds                   date         not null,
    city_id              smallint,
    ts_utc               timestamp,
    temperature_2m       numeric(5,1),
    precipitation        numeric(6,1),
    wind_speed_10m       numeric(5,1),
    relative_humidity_2m smallint
);
create index stage_weather_hourly_ds on stage.weather_hourly (ds);

create table core.weather_hourly (
    city_id              smallint     not null references core.city,
    ts_utc               timestamp    not null,
    ds                   date         generated always as (ts_utc::date) stored,
    temperature_2m       numeric(5,1) not null check (temperature_2m between -90 and 60),
    precipitation        numeric(6,1) not null check (precipitation >= 0),
    wind_speed_10m       numeric(5,1) not null check (wind_speed_10m >= 0),
    relative_humidity_2m smallint     not null check (relative_humidity_2m between 0 and 100),
    primary key (city_id, ts_utc)
);
create index core_weather_hourly_ds on core.weather_hourly (ds);

create table stage.quake_event (
    ds            date          not null,
    event_id      text          not null,
    updated_ms    bigint        not null,
    origin_ts_utc timestamp,
    magnitude     numeric(5,3),
    mag_type      text,
    place         text,
    latitude      numeric(10,7),
    longitude     numeric(10,7),
    depth_km      numeric(8,3),
    status        text,
    row_sha256    bytea         not null
);
create index stage_quake_event_ds on stage.quake_event (ds);

create table core.quake_event (
    event_id      text          primary key,
    updated_ms    bigint        not null,
    origin_ts_utc timestamp     not null,
    ds            date          generated always as (origin_ts_utc::date) stored,
    magnitude     numeric(5,3)  not null check (magnitude between -2 and 10),
    mag_type      text          not null,
    place         text,
    latitude      numeric(10,7) not null check (latitude between -90 and 90),
    longitude     numeric(10,7) not null check (longitude between -180 and 180),
    depth_km      numeric(8,3)  not null,
    status        text          not null check (status in ('automatic', 'reviewed')),
    row_sha256    bytea         not null
);
create index core_quake_event_ds on core.quake_event (ds);

create table stage.weather_daily (
    ds          date not null,
    city_id     smallint,
    hours       smallint,
    temp_min    numeric(5,1),
    temp_max    numeric(5,1),
    temp_mean   numeric(6,2),
    precip_sum  numeric(7,1),
    wind_max    numeric(5,1)
);

create table mart.weather_daily (
    ds          date         not null,
    city_id     smallint     not null references core.city,
    hours       smallint     not null check (hours between 1 and 24),
    temp_min    numeric(5,1) not null,
    temp_max    numeric(5,1) not null,
    temp_mean   numeric(6,2) not null,
    precip_sum  numeric(7,1) not null check (precip_sum >= 0),
    wind_max    numeric(5,1) not null,
    primary key (ds, city_id),
    check (temp_min <= temp_mean and temp_mean <= temp_max)
);

create table stage.quake_daily (
    ds              date not null,
    events          integer,
    reviewed_events integer,
    max_magnitude   numeric(5,3)
);

create table mart.quake_daily (
    ds              date    primary key,
    events          integer not null check (events > 0),
    reviewed_events integer not null check (reviewed_events between 0 and events),
    max_magnitude   numeric(5,3) not null
);

create table ops.run_log (
    dag_id        text        not null,
    ds            date        not null,
    run_id        text        not null,
    try_number    smallint    not null,
    status        text        not null check (status in ('published', 'audit_failed', 'failed')),
    rows_read     integer     not null check (rows_read >= 0),
    rows_written  integer     not null check (rows_written >= 0),
    rows_rejected integer     not null check (rows_rejected >= 0),
    rows_collapsed integer    not null check (rows_collapsed >= 0),
    input_sha256  char(64),
    logged_at     timestamptz not null default now(),
    primary key (dag_id, ds, run_id, try_number),
    check (rows_read = rows_written + rows_rejected + rows_collapsed)
);

create table ops.partition_hash (
    table_name   text        not null,
    ds           date        not null,
    run_id       text        not null,
    try_number   smallint    not null,
    input_sha256 char(64)    not null,
    row_count    integer     not null check (row_count >= 0),
    hash         char(64)    not null,
    logged_at    timestamptz not null default now(),
    primary key (table_name, ds, run_id, try_number)
);

create table ops.alert (
    alert_id   bigint      generated always as identity primary key,
    dag_id     text        not null,
    ds         date        not null,
    run_id     text        not null,
    check_name text        not null,
    violations integer     not null check (violations >= 0),
    detail     text,
    raised_at  timestamptz not null default now()
);

create view ops.rerun_hash_mismatch as
select table_name, ds, input_sha256, count(distinct hash) as distinct_hashes
from ops.partition_hash
group by table_name, ds, input_sha256
having count(distinct hash) > 1;

create function ops.quake_row_text(
    event_id text, updated_ms bigint, origin_ts_utc timestamp, magnitude numeric, mag_type text,
    place text, latitude numeric, longitude numeric, depth_km numeric, status text
) returns text
language sql stable
return concat_ws('|', quote_nullable(event_id), updated_ms, to_char(origin_ts_utc, 'YYYY-MM-DD"T"HH24:MI:SS.US'),
    magnitude, quote_nullable(mag_type), quote_nullable(place), latitude, longitude, depth_km, quote_nullable(status));

create function ops.weather_hourly_hash(p_ds date)
returns table (row_count bigint, hash text)
language sql stable
begin atomic
    select count(*),
           encode(sha256(convert_to(coalesce(string_agg(
               concat_ws('|', city_id, to_char(ts_utc, 'YYYY-MM-DD"T"HH24:MI:SS'),
                         temperature_2m, precipitation, wind_speed_10m, relative_humidity_2m),
               E'\n' order by city_id, ts_utc), ''), 'UTF8')), 'hex')
    from core.weather_hourly
    where ds = p_ds;
end;

create function ops.quake_event_hash(p_ds date)
returns table (row_count bigint, hash text)
language sql stable
begin atomic
    select count(*),
           encode(sha256(convert_to(coalesce(string_agg(
               ops.quake_row_text(event_id, updated_ms, origin_ts_utc, magnitude, mag_type,
                                  place, latitude, longitude, depth_km, status),
               E'\n' order by event_id collate "C"), ''), 'UTF8')), 'hex')
    from core.quake_event
    where ds = p_ds;
end;

create function ops.weather_daily_hash(p_ds date)
returns table (row_count bigint, hash text)
language sql stable
begin atomic
    select count(*),
           encode(sha256(convert_to(coalesce(string_agg(
               concat_ws('|', to_char(ds, 'YYYY-MM-DD'), city_id, hours, temp_min, temp_max,
                         temp_mean, precip_sum, wind_max),
               E'\n' order by city_id), ''), 'UTF8')), 'hex')
    from mart.weather_daily
    where ds = p_ds;
end;

create function ops.quake_daily_hash(p_ds date)
returns table (row_count bigint, hash text)
language sql stable
begin atomic
    select count(*),
           encode(sha256(convert_to(coalesce(string_agg(
               concat_ws('|', to_char(ds, 'YYYY-MM-DD'), events, reviewed_events, max_magnitude),
               E'\n' order by ds), ''), 'UTF8')), 'hex')
    from mart.quake_daily
    where ds = p_ds;
end;
