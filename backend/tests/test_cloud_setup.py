"""Tests for the Lambda start-up: keys from Parameter Store, the catalog's
writable copy, and putting written files back in S3.

S3 and Parameter Store are the boundary, so they are moto's in-process
fakes; everything on this side of them is real.
"""

import os
import time

import boto3
import pytest
from cloud_setup import (
    PREFIX,
    load_parameters,
    prepare_catalog,
    upload_changed,
)
from moto import mock_aws
from routers.reads import FeedbackIn, save_read_feedback
from tests.test_reads import _entry

BUCKET = "data"


@pytest.fixture
def aws(monkeypatch):
    """moto's fake AWS, in the region the stack uses."""
    monkeypatch.setenv("AWS_DEFAULT_REGION", "eu-west-2")
    with mock_aws():
        yield


@pytest.fixture
def bucket(aws):
    s3 = boto3.client("s3")
    s3.create_bucket(
        Bucket=BUCKET,
        CreateBucketConfiguration={"LocationConstraint": "eu-west-2"},
    )
    return s3


def _keys(s3) -> list[str]:
    listed = s3.list_objects_v2(Bucket=BUCKET).get("Contents", [])
    return sorted(obj["Key"] for obj in listed)


# ── Keys ───────────────────────────────────────────────────


def test_parameters_become_variables_named_by_their_last_segment(
    aws, monkeypatch
):
    monkeypatch.delenv("TEST_PROVIDER_KEY", raising=False)
    boto3.client("ssm").put_parameter(
        Name="/agents7/ui/TEST_PROVIDER_KEY",
        Value="sk-test",
        Type="SecureString",
    )

    load_parameters("/agents7/ui/")

    assert os.environ["TEST_PROVIDER_KEY"] == "sk-test"
    monkeypatch.delenv("TEST_PROVIDER_KEY")


def test_a_variable_already_set_wins(aws, monkeypatch):
    monkeypatch.setenv("TEST_PROVIDER_KEY", "from-env")
    boto3.client("ssm").put_parameter(
        Name="/agents7/ui/TEST_PROVIDER_KEY",
        Value="from-store",
        Type="SecureString",
    )

    load_parameters("/agents7/ui/")

    assert os.environ["TEST_PROVIDER_KEY"] == "from-env"


# ── The writable copy ──────────────────────────────────────


def test_copy_holds_the_image_catalog(bucket, tmp_path):
    source = tmp_path / "image"
    (source / "agent").mkdir(parents=True)
    (source / "agent" / "config.yml").write_text("name: a\n")

    target = prepare_catalog(BUCKET, source, tmp_path / "copy")

    assert (target / "agent" / "config.yml").read_text() == "name: a\n"


def test_bucket_files_are_laid_over_the_copy(bucket, tmp_path):
    source = tmp_path / "image"
    (source / "agent").mkdir(parents=True)
    (source / "agent" / "feedback.yml").write_text("old\n")
    bucket.put_object(
        Bucket=BUCKET, Key=PREFIX + "agent/feedback.yml", Body=b"new\n"
    )
    bucket.put_object(
        Bucket=BUCKET, Key=PREFIX + "agent/facts/david.json", Body=b"[]"
    )

    target = prepare_catalog(BUCKET, source, tmp_path / "copy")

    assert (target / "agent" / "feedback.yml").read_text() == "new\n"
    assert (target / "agent" / "facts" / "david.json").read_text() == "[]"


def test_a_key_climbing_out_of_the_catalog_is_skipped(bucket, tmp_path):
    source = tmp_path / "image"
    source.mkdir()
    bucket.put_object(Bucket=BUCKET, Key=PREFIX + "../escaped", Body=b"x")

    prepare_catalog(BUCKET, source, tmp_path / "copy")

    assert not (tmp_path / "escaped").exists()


# ── Putting writes back ────────────────────────────────────


def test_only_files_written_since_go_up(bucket, tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_BUCKET", BUCKET)
    (tmp_path / "old.yml").write_text("old")
    old = time.time() - 60
    os.utime(tmp_path / "old.yml", (old, old))
    since = time.time() - 1
    (tmp_path / "agent").mkdir()
    (tmp_path / "agent" / "new.yml").write_text("new")

    keys = upload_changed(tmp_path, since)

    assert keys == [PREFIX + "agent/new.yml"]
    assert _keys(bucket) == [PREFIX + "agent/new.yml"]


def test_sqlite_stores_stay_on_the_worker(bucket, tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_BUCKET", BUCKET)
    since = time.time() - 1
    (tmp_path / "calls.db").write_bytes(b"sqlite")

    assert upload_changed(tmp_path, since) == []


def test_nothing_goes_up_without_a_bucket(tmp_path, monkeypatch):
    monkeypatch.delenv("DATA_BUCKET", raising=False)
    (tmp_path / "new.yml").write_text("new")

    assert upload_changed(tmp_path, 0) == []


# ── Through a route ────────────────────────────────────────


def test_saved_feedback_reaches_the_bucket(
    bucket,
    catalog,
    read_path,
    monkeypatch,
):
    monkeypatch.setenv("DATA_BUCKET", BUCKET)

    save_read_feedback(read_path, FeedbackIn(entries=[_entry()]))

    assert _keys(bucket) == [PREFIX + read_path + "/feedback.yml"]
