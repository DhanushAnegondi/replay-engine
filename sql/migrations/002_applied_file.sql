create table ops.applied_file (
    source text     not null,
    sha256 char(64) not null,
    primary key (source, sha256)
);
