"""
`manage.py check_export_storage` — end-to-end check of the Anki export S3
bucket: writes a test file under `exports/_healthcheck/`, downloads it through
a presigned URL and deletes it. Confirms the bucket, region, credentials and
the three IAM permissions the system uses (`s3:PutObject`, `s3:GetObject`,
`s3:DeleteObject`), and turns typical AWS errors into instructions.
"""

import uuid

import requests
from botocore.exceptions import ClientError, NoCredentialsError
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.decks.infrastructure import export_storage


def _explain(error: Exception) -> str:
    bucket = settings.AWS_S3_EXPORT_BUCKET
    if isinstance(error, NoCredentialsError):
        return (
            "Missing AWS credentials: set AWS_ACCESS_KEY_ID and "
            "AWS_SECRET_ACCESS_KEY in django/.env (keys of the dedicated IAM user)."
        )
    if isinstance(error, ClientError):
        code = error.response.get("Error", {}).get("Code", "")
        if code in {"NoSuchBucket", "404"}:
            return f"Bucket '{bucket}' does not exist (or the name in AWS_S3_EXPORT_BUCKET is wrong)."
        if code in {"AccessDenied", "AllAccessDisabled", "403"}:
            return (
                "Access denied by IAM. The user needs these permissions on "
                f"resource arn:aws:s3:::{bucket}/exports/* : s3:PutObject, "
                "s3:GetObject and s3:DeleteObject."
            )
        if code in {"InvalidAccessKeyId", "SignatureDoesNotMatch"}:
            return (
                "Invalid access key: check AWS_ACCESS_KEY_ID and "
                "AWS_SECRET_ACCESS_KEY (no spaces; the secret key is only shown "
                "once, when it is created)."
            )
        if code in {
            "PermanentRedirect",
            "301",
            "AuthorizationHeaderMalformed",
            "IllegalLocationConstraintException",
        }:
            return (
                f"Bucket '{bucket}' is in a different region than "
                f"AWS_S3_REGION_NAME='{settings.AWS_S3_REGION_NAME}'. Check the "
                "bucket's region in the console and update the variable."
            )
        return f"S3 error ({code}): {error}"
    return f"Unexpected failure: {error!r}"


class Command(BaseCommand):
    help = "Check the export S3 bucket (upload, presigned URL, delete)."

    def handle(self, *args, **options):
        bucket = settings.AWS_S3_EXPORT_BUCKET
        if not bucket:
            raise CommandError(
                "AWS_S3_EXPORT_BUCKET is not set: add the bucket name to django/.env."
            )

        probe = uuid.uuid4().hex
        key = f"exports/_healthcheck/{probe}.txt"
        payload = f"anki-generator healthcheck {probe}".encode()
        self.stdout.write(f"Bucket: {bucket} | region: {settings.AWS_S3_REGION_NAME}")

        try:
            export_storage.upload_apkg(key, payload)
            self.stdout.write("  PutObject    OK (wrote the test file)")

            url = export_storage.presigned_download_url(key)
            response = requests.get(url, timeout=15)
            if response.status_code != 200 or response.content != payload:
                raise CommandError(
                    f"The presigned URL did not return the file (HTTP {response.status_code}). "
                    "Check GetObject and, in dev with local S3, AWS_S3_PUBLIC_ENDPOINT_URL."
                )
            self.stdout.write(
                "  GetObject    OK (downloaded through the presigned URL)"
            )

            export_storage.delete_object(key)
            self.stdout.write("  DeleteObject OK (deleted the test file)")
        except CommandError:
            raise
        except Exception as error:  # noqa: BLE001 — turned into an actionable message
            raise CommandError(_explain(error)) from error
        finally:
            try:  # best effort: never leave the test file behind
                export_storage.delete_object(key)
            except Exception:  # noqa: BLE001
                pass

        self.stdout.write(self.style.SUCCESS("OK — the export S3 bucket is ready."))
