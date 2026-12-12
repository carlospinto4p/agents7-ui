"""Prepare the process for AWS Lambda, on import.

Does nothing unless its variables are set, so a backend on a computer
or in Compose is untouched. On Lambda it does two things, and both
have to happen before `routers.catalog` and `routers.reads` read
``CATALOG_PATH`` at import time, so `main` imports this module right
after `env_setup`:

- **Keys.** With ``PARAMETER_PATH`` set (``/agents7/ui/``), every
  Parameter Store value under that path goes into the environment
  under its last segment, so ``/agents7/ui/ANTHROPIC_API_KEY`` becomes
  ``ANTHROPIC_API_KEY``. A variable already set wins.
- **A writable catalog.** A Lambda's image is read-only and its
  ``/tmp`` starts empty on every new worker, yet three things the UI
  does write into the catalog: the Reads page's feedback, "save as
  read", and an agent's remembered character facts. With
  ``DATA_BUCKET`` set, the catalog in the image is copied to
  ``/tmp/catalog``, the bucket's ``catalog/`` objects are laid over
  it, and ``CATALOG_PATH`` is pointed at the copy. Each of those three
  writes then calls `upload_changed`, which puts back what changed.

Two warm workers each hold their own copy, and one does not see the
other's writes until it is replaced. For one person using the UI from
a phone that is rare and harmless; it is not a shared database.
"""

import logging
import os
import shutil
import time
from pathlib import Path

# First, so a variable set in the repository's `.env` is seen here
# however `main`'s imports end up sorted.
import env_setup  # noqa: F401

logger = logging.getLogger(__name__)

#: Where the writable copy of the catalog lives on a Lambda worker.
LOCAL_CATALOG = Path("/tmp/catalog")
#: The bucket prefix the catalog's files are kept under.
PREFIX = "catalog/"
#: Files that are rewritten constantly or make no sense elsewhere:
#: SQLite stores (call logs, caches) stay on the worker.
_NOT_UPLOADED = (".db", ".db-journal", ".db-wal", ".db-shm")


def load_parameters(path: str) -> int:
    """Put every Parameter Store value under *path* into the env.

    :param path: A parameter path such as ``/agents7/ui/``.
    :return: How many variables were set.
    """
    import boto3

    client = boto3.client("ssm")
    pages = client.get_paginator("get_parameters_by_path").paginate(
        Path=path, WithDecryption=True
    )
    count = 0
    for page in pages:
        for param in page["Parameters"]:
            name = param["Name"].rsplit("/", 1)[-1]
            if name not in os.environ:
                os.environ[name] = param["Value"]
                count += 1
    return count


def prepare_catalog(bucket: str, source: Path, target: Path) -> Path:
    """Copy the catalog to *target* and lay the bucket's files over it.

    :param bucket: The S3 bucket holding ``catalog/`` objects.
    :param source: The catalog in the image.
    :param target: Where the writable copy goes.
    :return: *target*.
    """
    import boto3

    if not target.exists():
        shutil.copytree(source, target, symlinks=True)
    s3 = boto3.client("s3")
    pages = s3.get_paginator("list_objects_v2").paginate(
        Bucket=bucket, Prefix=PREFIX
    )
    for page in pages:
        for obj in page.get("Contents", []):
            relative = obj["Key"][len(PREFIX) :]
            dest = (target / relative).resolve()
            if not relative or not dest.is_relative_to(target.resolve()):
                logger.warning("Skipped bucket object %s", obj["Key"])
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            s3.download_file(bucket, obj["Key"], str(dest))
    return target


def upload_changed(root: Path, since: float) -> list[str]:
    """Put every catalog file written since *since* into the bucket.

    A no-op without ``DATA_BUCKET``. Called by each route that writes
    into the catalog, with the time it started.

    :param root: The catalog, as the calling router knows it.
    :param since: An epoch second, from `time.time`.
    :return: The keys uploaded.
    """
    bucket = os.getenv("DATA_BUCKET")
    if not bucket:
        return []
    import boto3

    s3 = boto3.client("s3")
    keys = []
    for path in root.rglob("*"):
        if (
            not path.is_file()
            or path.name.endswith(_NOT_UPLOADED)
            or path.stat().st_mtime < since
        ):
            continue
        key = PREFIX + path.relative_to(root).as_posix()
        s3.upload_file(str(path), bucket, key)
        keys.append(key)
    return keys


def _setup() -> None:
    if path := os.getenv("PARAMETER_PATH"):
        logger.info("Loaded %d keys from %s", load_parameters(path), path)
    if bucket := os.getenv("DATA_BUCKET"):
        source = Path(os.environ["CATALOG_PATH"])
        started = time.perf_counter()
        prepare_catalog(bucket, source, LOCAL_CATALOG)
        os.environ["CATALOG_PATH"] = str(LOCAL_CATALOG)
        logger.info(
            "Catalog copied to %s in %.1fs",
            LOCAL_CATALOG,
            time.perf_counter() - started,
        )


_setup()
