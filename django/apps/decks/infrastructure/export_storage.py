"""
S3 storage for Anki exports.

The bucket is private; downloads always go through a short-lived presigned
URL, **signed locally on every request** (HMAC — no network call to S3) and
never stored or logged. Credentials come from the environment
(`AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY`), never from settings or code.
"""

import unicodedata
from urllib.parse import quote

import boto3
from botocore.config import Config
from django.conf import settings


def export_key(owner_id: str, deck_id: str, content_hash: str) -> str:
    """Key scoped by owner and deck; the hash identifies the content."""
    return f"exports/{owner_id}/{deck_id}/{content_hash}.apkg"


def _client(endpoint_url: str = ""):
    return boto3.client(
        "s3",
        region_name=settings.AWS_S3_REGION_NAME,
        endpoint_url=endpoint_url or None,
        config=Config(
            signature_version="s3v4",
            # a local S3 (dev) needs path-style addressing; the default works on real AWS
            s3={"addressing_style": "path" if endpoint_url else "auto"},
        ),
    )


def upload_apkg(key: str, data: bytes) -> None:
    """Write the `.apkg` to the bucket. S3 errors propagate (`ClientError`) —
    the caller decides how to handle them (the task marks the export as failed)."""
    _client(settings.AWS_S3_ENDPOINT_URL).put_object(
        Bucket=settings.AWS_S3_EXPORT_BUCKET,
        Key=key,
        Body=data,
        ContentType="application/octet-stream",
    )


def delete_object(key: str) -> None:
    _client(settings.AWS_S3_ENDPOINT_URL).delete_object(
        Bucket=settings.AWS_S3_EXPORT_BUCKET, Key=key
    )


def _content_disposition(download_name: str) -> str:
    ascii_name = (
        unicodedata.normalize("NFKD", download_name).encode("ascii", "ignore").decode()
        or "deck.apkg"
    )
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(download_name)}"


def presigned_download_url(key: str, download_name: str = "") -> str:
    """Download URL valid for `EXPORT_DOWNLOAD_URL_TTL_SECONDS` (15 min)."""
    params = {"Bucket": settings.AWS_S3_EXPORT_BUCKET, "Key": key}
    if download_name:
        params["ResponseContentDisposition"] = _content_disposition(download_name)

    # the signed host must be reachable by whoever opens the URL
    endpoint = settings.AWS_S3_PUBLIC_ENDPOINT_URL or settings.AWS_S3_ENDPOINT_URL
    return _client(endpoint).generate_presigned_url(
        "get_object",
        Params=params,
        ExpiresIn=settings.EXPORT_DOWNLOAD_URL_TTL_SECONDS,
    )
