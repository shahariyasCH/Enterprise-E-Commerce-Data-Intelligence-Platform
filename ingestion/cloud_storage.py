"""
Cloud Storage Adapters (AWS S3 + Extensible Azure Blob & Google Cloud Storage).

Provides a unified abstraction for raw data lake uploads/downloads.
Uses AWS IAM credentials or instance profiles when configured; otherwise
operates safely in dry-run / local-lake mode so the local MVP runs offline.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

from config import CLOUD_CONFIG

logger = logging.getLogger(__name__)


class CloudStorageAdapter(ABC):
    """Abstract interface for cloud object storage data lakes."""

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if credentials and target bucket/container are present."""

    @abstractmethod
    def upload_file(self, local_path: Path, remote_key: str) -> dict:
        """Upload a local file to the cloud data lake."""


class S3StorageAdapter(CloudStorageAdapter):
    """AWS S3 data lake adapter supporting IAM keys or IAM role profiles."""

    def __init__(self, bucket: Optional[str] = None, region: Optional[str] = None) -> None:
        self.bucket = bucket or CLOUD_CONFIG.aws_s3_bucket
        self.region = region or CLOUD_CONFIG.aws_region

    def is_configured(self) -> bool:
        return bool(self.bucket)

    def upload_file(self, local_path: Path, remote_key: str) -> dict:
        if not self.is_configured():
            return {
                "status": "skipped",
                "provider": "aws_s3",
                "reason": "AWS_S3_BUCKET not configured (local data/raw lake used instead).",
            }
        try:
            import boto3  # type: ignore

            session_kwargs = {"region_name": self.region}
            if CLOUD_CONFIG.aws_access_key_id and CLOUD_CONFIG.aws_secret_access_key:
                session_kwargs["aws_access_key_id"] = CLOUD_CONFIG.aws_access_key_id
                session_kwargs["aws_secret_access_key"] = CLOUD_CONFIG.aws_secret_access_key

            client = boto3.client("s3", **session_kwargs)
            client.upload_file(str(local_path), self.bucket, remote_key)
            logger.info("Uploaded %s to s3://%s/%s", local_path, self.bucket, remote_key)
            return {
                "status": "uploaded",
                "provider": "aws_s3",
                "uri": f"s3://{self.bucket}/{remote_key}",
            }
        except Exception as exc:
            logger.warning("S3 upload skipped/failed: %s", exc)
            return {"status": "failed", "provider": "aws_s3", "error": str(exc)}


class AzureBlobStorageAdapter(CloudStorageAdapter):
    """Extensible Azure Blob Storage adapter stub."""

    def __init__(self, container: Optional[str] = None) -> None:
        self.conn_str = CLOUD_CONFIG.azure_conn_str
        self.container = container or CLOUD_CONFIG.azure_container

    def is_configured(self) -> bool:
        return bool(self.conn_str and self.container)

    def upload_file(self, local_path: Path, remote_key: str) -> dict:
        if not self.is_configured():
            return {
                "status": "skipped",
                "provider": "azure_blob",
                "reason": "AZURE_STORAGE_CONNECTION_STRING not configured.",
            }
        return {
            "status": "not_installed",
            "provider": "azure_blob",
            "reason": "Install azure-storage-blob to enable live Azure uploads.",
        }


class GCSStorageAdapter(CloudStorageAdapter):
    """Extensible Google Cloud Storage adapter stub."""

    def __init__(self, bucket: Optional[str] = None) -> None:
        self.project_id = CLOUD_CONFIG.gcp_project_id
        self.bucket = bucket or CLOUD_CONFIG.gcs_bucket

    def is_configured(self) -> bool:
        return bool(self.project_id and self.bucket)

    def upload_file(self, local_path: Path, remote_key: str) -> dict:
        if not self.is_configured():
            return {
                "status": "skipped",
                "provider": "gcp_gcs",
                "reason": "GCP_PROJECT_ID or GCS_BUCKET_NAME not configured.",
            }
        return {
            "status": "not_installed",
            "provider": "gcp_gcs",
            "reason": "Install google-cloud-storage to enable live GCS uploads.",
        }
