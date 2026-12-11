select count(*) as rerun_hash_mismatch from ops.rerun_hash_mismatch;

select table_name,
       count(*) as days,
       min(passes) as min_passes,
       max(passes) as max_passes,
       count(*) filter (where distinct_hashes = 1) as days_one_hash
from (
    select table_name, ds, count(*) as passes, count(distinct hash) as distinct_hashes
    from ops.partition_hash
    where ds between '2024-01-01' and '2024-03-31'
    group by table_name, ds
) t
group by table_name
order by table_name;

select dag_id, status, count(*) as run_log_rows, count(distinct ds) as days,
       count(*) filter (where rows_read <> rows_written + rows_rejected + rows_collapsed) as equation_broken
from ops.run_log
where ds between '2024-01-01' and '2024-03-31'
group by dag_id, status
order by dag_id, status;

select dag_id, count(distinct ds) as days_published
from ops.run_log
where status = 'published' and ds between '2024-01-01' and '2024-03-31'
group by dag_id
order by dag_id;
