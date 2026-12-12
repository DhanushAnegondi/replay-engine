# M3.1c: daily_marts load task durations (Spark local mode)

Lead query, 2026-12-12, Airflow metadata DB. Covers every backfill run of daily_marts so far (M3.1, the M3.1b smoke and the M4.2 demo). task_instance keeps the latest try per task instance.

```sql
select ti.state, count(*) as tries, round(avg(ti.duration)::numeric,1) as mean_s, round(min(ti.duration)::numeric,1) as min_s, round(max(ti.duration)::numeric,1) as max_s from task_instance ti join dag_run dr on dr.dag_id = ti.dag_id and dr.run_id = ti.run_id where ti.dag_id = 'daily_marts' and ti.task_id = 'load' and dr.run_type = 'backfill' group by ti.state order by ti.state;
```

```
  state  | tries | mean_s | min_s | max_s 
---------+-------+--------+-------+-------
 failed  |     2 |   31.3 |  31.2 |  31.3
 success |   480 |   19.6 |  10.4 |  24.8
(2 rows)

```
