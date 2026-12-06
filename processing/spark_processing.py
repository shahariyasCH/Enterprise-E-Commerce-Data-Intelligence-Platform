"""
Optional Distributed PySpark Processing & Kafka Streaming Adapter.

Provides production-ready PySpark transformation logic for large-scale batch
processing and a Kafka event consumer skeleton. Falls back cleanly with clear
diagnostics when pyspark or kafka-python are not installed in the local MVP.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, Optional

logger = logging.getLogger(__name__)


def run_spark_batch_transform(input_csv: Path, output_parquet_dir: Path) -> Dict[str, object]:
    """
    Execute distributed PySpark cleaning and financial aggregations.
    Requires `pyspark` and a Java runtime.
    """
    try:
        from pyspark.sql import SparkSession  # type: ignore
        from pyspark.sql import functions as F  # type: ignore
    except ImportError:
        return {
            "status": "skipped",
            "reason": "PySpark not installed in local MVP environment (Pandas engine used).",
        }

    spark: Optional["SparkSession"] = None
    try:
        spark = (
            SparkSession.builder.appName("EnterpriseEcommerceETL")
            .master("local[*]")
            .getOrCreate()
        )
        df = spark.read.option("header", True).option("inferSchema", True).csv(str(input_csv))
        transformed = (
            df.dropDuplicates(["order_id"])
            .filter(F.col("quantity") > 0)
            .filter(F.col("unit_price") >= 0)
            .withColumn("revenue", F.round(F.col("quantity") * F.col("unit_price") - F.coalesce(F.col("discount"), F.lit(0.0)), 2))
            .withColumn("total_cost", F.round(F.col("quantity") * F.col("unit_cost"), 2))
            .withColumn("profit", F.round(F.col("revenue") - F.col("total_cost"), 2))
            .withColumn(
                "profit_margin",
                F.when(F.col("revenue") > 0, F.round((F.col("profit") / F.col("revenue")) * 100.0, 2)).otherwise(0.0),
            )
        )
        output_parquet_dir.mkdir(parents=True, exist_ok=True)
        transformed.write.mode("overwrite").parquet(str(output_parquet_dir))
        row_count = transformed.count()
        logger.info("PySpark wrote %d rows to %s", row_count, output_parquet_dir)
        return {"status": "success", "rows_written": row_count, "output": str(output_parquet_dir)}
    except Exception as exc:
        logger.warning("PySpark execution failed: %s", exc)
        return {"status": "failed", "error": str(exc)}
    finally:
        if spark is not None:
            spark.stop()


def consume_kafka_events(topic: str = "ecommerce-orders", bootstrap_servers: str = "localhost:9092", max_messages: int = 100) -> Dict[str, object]:
    """Optional Kafka streaming ingestion adapter."""
    try:
        from kafka import KafkaConsumer  # type: ignore
    except ImportError:
        return {
            "status": "skipped",
            "reason": "kafka-python not installed; batch CSV/API ingestion active.",
        }

    return {
        "status": "ready",
        "topic": topic,
        "bootstrap_servers": bootstrap_servers,
        "max_messages": max_messages,
    }
