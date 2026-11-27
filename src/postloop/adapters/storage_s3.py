from datetime import timedelta
from typing import Any

import boto3  # type: ignore[import-untyped]
from botocore.exceptions import ClientError  # type: ignore[import-untyped]

from postloop.config import Settings


class S3Storage:
    """Storage port on an S3-compatible service (MinIO locally)."""

    def __init__(self, settings: Settings) -> None:
        self.bucket = settings.s3_bucket
        self.client: Any = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url or None,
            aws_access_key_id=settings.s3_access_key_id,
            aws_secret_access_key=settings.s3_secret_access_key,
            region_name=settings.s3_region,
        )

    @staticmethod
    def _check(key: str) -> str:
        if key.startswith("/") or ".." in key.split("/"):
            raise ValueError("key escapes storage root")
        return key

    def put(self, key: str, data: bytes, content_type: str) -> None:
        self.client.put_object(
            Bucket=self.bucket, Key=self._check(key), Body=data, ContentType=content_type
        )

    def get(self, key: str) -> bytes:
        try:
            body: bytes = self.client.get_object(Bucket=self.bucket, Key=self._check(key))[
                "Body"
            ].read()
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "NoSuchKey":
                raise KeyError(key) from None
            raise
        return body

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=self._check(key))  # no error if missing

    def signed_url(self, key: str, expires_in: timedelta) -> str:
        url: str = self.client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": self._check(key)},
            ExpiresIn=int(expires_in.total_seconds()),
        )
        return url
