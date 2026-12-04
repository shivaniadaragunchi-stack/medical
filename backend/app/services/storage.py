import io
import re
import uuid
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from app.core.config import settings

if TYPE_CHECKING:
    from minio import Minio

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(filename: str) -> str:
    base = Path(filename).name.strip() or "document"
    cleaned = _SAFE_FILENAME_RE.sub("_", base)
    return cleaned[:120]


def build_tenant_storage_key(
    clinic_id: int, patient_id: int, filename: str
) -> str:
    safe_name = sanitize_filename(filename)
    return f"tenants/{clinic_id}/patients/{patient_id}/{uuid.uuid4().hex}_{safe_name}"


@lru_cache
def get_minio_client() -> "Minio":
    from minio import Minio

    return Minio(
        endpoint=settings.MINIO_ENDPOINT,
        access_key=settings.MINIO_ACCESS_KEY,
        secret_key=settings.MINIO_SECRET_KEY,
        secure=settings.MINIO_USE_SSL,
    )


class StorageService:
    """Tenant-scoped diagnostic document storage (local filesystem or MinIO S3)."""

    def __init__(self) -> None:
        self._backend = settings.STORAGE_BACKEND.lower()
        self._root = Path(settings.LOCAL_STORAGE_PATH).resolve()

    def save_bytes(
        self, storage_key: str, content: bytes, content_type: str
    ) -> None:
        if self._backend == "minio":
            client = get_minio_client()
            if not client.bucket_exists(settings.MINIO_BUCKET):
                client.make_bucket(settings.MINIO_BUCKET)
            client.put_object(
                bucket_name=settings.MINIO_BUCKET,
                object_name=storage_key,
                data=io.BytesIO(content),
                length=len(content),
                content_type=content_type,
            )
            return

        target = (self._root / storage_key).resolve()
        if not str(target).startswith(str(self._root)):
            raise ValueError("Invalid storage key path")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)

    def read_bytes(self, storage_key: str) -> bytes:
        if self._backend == "minio":
            client = get_minio_client()
            response = client.get_object(settings.MINIO_BUCKET, storage_key)
            try:
                return response.read()
            finally:
                response.close()
                response.release_conn()

        target = (self._root / storage_key).resolve()
        if not str(target).startswith(str(self._root)) or not target.is_file():
            raise FileNotFoundError("Diagnostic object not found in storage")
        return target.read_bytes()
