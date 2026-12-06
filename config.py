"""
Centralized configuration for the Enterprise E-Commerce Data Intelligence Platform.
Loads environment variables safely via python-dotenv without hardcoding secrets.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class PathConfig:
    base_dir: Path = BASE_DIR
    data_dir: Path = BASE_DIR / "data"
    raw_dir: Path = BASE_DIR / "data" / "raw"
    processed_dir: Path = BASE_DIR / "data" / "processed"
    sample_dir: Path = BASE_DIR / "data" / "sample"
    exports_dir: Path = BASE_DIR / "exports"
    powerbi_dir: Path = BASE_DIR / "exports" / "powerbi"
    tableau_dir: Path = BASE_DIR / "exports" / "tableau"
    quality_reports_dir: Path = BASE_DIR / "quality" / "reports"
    sql_dir: Path = BASE_DIR / "analytics" / "sql"
    db_path: Path = BASE_DIR / os.getenv("SQLITE_DB_PATH", "data/ecommerce.db")

    def ensure_directories(self) -> None:
        for d in (
            self.data_dir,
            self.raw_dir,
            self.processed_dir,
            self.sample_dir,
            self.exports_dir,
            self.powerbi_dir,
            self.tableau_dir,
            self.quality_reports_dir,
            self.sql_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)


@dataclass(frozen=True)
class DatabaseConfig:
    sqlite_path: Path = PathConfig.db_path
    postgres_host: str = os.getenv("POSTGRES_HOST", "localhost")
    postgres_port: int = int(os.getenv("POSTGRES_PORT", "5432"))
    postgres_db: str = os.getenv("POSTGRES_DB", "ecommerce_db")
    postgres_user: str = os.getenv("POSTGRES_USER", "postgres")
    postgres_password: str = os.getenv("POSTGRES_PASSWORD", "")


@dataclass(frozen=True)
class SnowflakeConfig:
    account: str = os.getenv("SNOWFLAKE_ACCOUNT", "")
    user: str = os.getenv("SNOWFLAKE_USER", "")
    password: str = os.getenv("SNOWFLAKE_PASSWORD", "")
    role: str = os.getenv("SNOWFLAKE_ROLE", "ACCOUNTADMIN")
    warehouse: str = os.getenv("SNOWFLAKE_WAREHOUSE", "COMPUTE_WH")
    database: str = os.getenv("SNOWFLAKE_DATABASE", "ECOMMERCE_DB")
    schema: str = os.getenv("SNOWFLAKE_SCHEMA", "ANALYTICS")

    @property
    def is_configured(self) -> bool:
        return bool(self.account and self.user and self.password)


@dataclass(frozen=True)
class CloudConfig:
    aws_access_key_id: str = os.getenv("AWS_ACCESS_KEY_ID", "")
    aws_secret_access_key: str = os.getenv("AWS_SECRET_ACCESS_KEY", "")
    aws_region: str = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
    aws_s3_bucket: str = os.getenv("AWS_S3_BUCKET", "")
    azure_conn_str: str = os.getenv("AZURE_STORAGE_CONNECTION_STRING", "")
    azure_container: str = os.getenv("AZURE_STORAGE_CONTAINER", "ecommerce-raw")
    gcp_project_id: str = os.getenv("GCP_PROJECT_ID", "")
    gcs_bucket: str = os.getenv("GCS_BUCKET_NAME", "")


@dataclass(frozen=True)
class AIConfig:
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")


@dataclass(frozen=True)
class PipelineConfig:
    api_url: str = os.getenv("ECOMMERCE_API_URL", "https://fakestoreapi.com/products")
    api_timeout: int = int(os.getenv("ECOMMERCE_API_TIMEOUT", "10"))
    valid_payment_statuses: tuple[str, ...] = ("Paid", "Pending", "Refunded", "Failed")
    valid_shipping_statuses: tuple[str, ...] = (
        "Delivered",
        "Shipped",
        "Processing",
        "Cancelled",
        "Returned",
    )
    valid_channels: tuple[str, ...] = (
        "Web Store",
        "Mobile App",
        "Marketplace",
        "Social Commerce",
        "B2B Direct",
    )
    canonical_categories: tuple[str, ...] = (
        "Electronics",
        "Apparel & Fashion",
        "Home & Kitchen",
        "Beauty & Personal Care",
        "Sports & Outdoors",
        "Office & Stationery",
    )


PATHS = PathConfig()
DB_CONFIG = DatabaseConfig()
SNOWFLAKE_CONFIG = SnowflakeConfig()
CLOUD_CONFIG = CloudConfig()
AI_CONFIG = AIConfig()
PIPELINE_CONFIG = PipelineConfig()
