import logging
import os
from datetime import date
from urllib.parse import unquote, urlparse

from pyspark.sql import DataFrame, Observation, SparkSession
from pyspark.sql import functions as F

log = logging.getLogger(__name__)

_spark: SparkSession | None = None


def get_spark() -> SparkSession:
    global _spark
    if _spark is None:
        _spark = (
            SparkSession.builder.master("local[2]")
            .appName("replay-marts")
            .config("spark.jars", "/opt/spark-jars/postgresql.jar")
            .config("spark.ui.enabled", "false")
            .config("spark.speculation", "false")
            .config("spark.sql.shuffle.partitions", "2")
            .config("spark.sql.session.timeZone", "UTC")
            .config("spark.sql.ansi.enabled", "true")
            .getOrCreate()
        )
        log.info(
            "spark %s tz=%s ansi=%s",
            _spark.version,
            _spark.conf.get("spark.sql.session.timeZone"),
            _spark.conf.get("spark.sql.ansi.enabled"),
        )
    return _spark


def _jdbc_options() -> dict[str, str]:
    u = urlparse(os.environ["WAREHOUSE_DSN"])
    return {
        "url": f"jdbc:postgresql://{u.hostname}:{u.port or 5432}{u.path}",
        "user": unquote(u.username or ""),
        "password": unquote(u.password or ""),
        "driver": "org.postgresql.Driver",
    }


def _read(spark: SparkSession, query: str) -> DataFrame:
    return spark.read.format("jdbc").options(**_jdbc_options()).option("query", query).load()


def _append(df: DataFrame, table: str) -> int:
    seen = Observation(table)
    df.observe(seen, F.count(F.lit(1)).alias("n")).write.format("jdbc").options(**_jdbc_options()).option(
        "dbtable", table
    ).mode("append").save()
    return int(seen.get["n"])


def _weather_daily(spark: SparkSession, ds: date) -> DataFrame:
    hourly = _read(
        spark,
        "select ds, city_id, temperature_2m, precipitation, wind_speed_10m "
        f"from core.weather_hourly where ds = date '{ds.isoformat()}'",
    )
    return hourly.groupBy("ds", "city_id").agg(
        F.count(F.lit(1)).cast("short").alias("hours"),
        F.min("temperature_2m").cast("decimal(5,1)").alias("temp_min"),
        F.max("temperature_2m").cast("decimal(5,1)").alias("temp_max"),
        F.round(F.avg("temperature_2m"), 2).cast("decimal(6,2)").alias("temp_mean"),
        F.sum("precipitation").cast("decimal(7,1)").alias("precip_sum"),
        F.max("wind_speed_10m").cast("decimal(5,1)").alias("wind_max"),
    )


def _quake_daily(spark: SparkSession, ds: date) -> DataFrame:
    events = _read(
        spark,
        f"select ds, status, magnitude from core.quake_event where ds = date '{ds.isoformat()}'"
        " and status <> 'deleted'",
    )
    return events.groupBy("ds").agg(
        F.count(F.lit(1)).cast("int").alias("events"),
        F.sum(F.when(F.col("status") == "reviewed", 1).otherwise(0)).cast("int").alias("reviewed_events"),
        F.max("magnitude").cast("decimal(5,3)").alias("max_magnitude"),
    )


def build(ds: date) -> dict[str, int]:
    spark = get_spark()
    return {
        "weather_daily": _append(_weather_daily(spark, ds), "stage.weather_daily"),
        "quake_daily": _append(_quake_daily(spark, ds), "stage.quake_daily"),
    }
