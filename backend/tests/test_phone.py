"""The phone's QR code: what it holds, and who may ask for it."""

import json

import boto3
import pytest
import segno
from fastapi import FastAPI
from fastapi.testclient import TestClient
from main import app as shared_app
from moto import mock_aws
from routers import phone

URL = "https://example.lambda-url.eu-west-2.on.aws/"


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(phone.router)
    return TestClient(app)


@pytest.fixture
def aws(monkeypatch):
    """moto's fake AWS, never this computer's own account."""
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    with mock_aws():
        yield


def test_the_code_holds_the_address_and_the_key(aws, client, monkeypatch):
    boto3.client("ssm", region_name=phone.REGION).put_parameter(
        Name=phone.KEY_PARAMETER, Value="k3y", Type="SecureString"
    )
    lambdas = boto3.client("lambda", region_name=phone.REGION)
    role = boto3.client("iam").create_role(
        RoleName="test", AssumeRolePolicyDocument="{}"
    )["Role"]["Arn"]
    lambdas.create_function(
        FunctionName=phone.FUNCTION_NAME,
        Role=role,
        Runtime="python3.12",
        Handler="a.b",
        Code={"ZipFile": b"x"},
    )
    url = lambdas.create_function_url_config(
        FunctionName=phone.FUNCTION_NAME, AuthType="NONE"
    )["FunctionUrl"].rstrip("/")
    encoded = []
    make = segno.make
    monkeypatch.setattr(
        segno, "make", lambda text, **kw: encoded.append(text) or make(text)
    )

    answer = client.get("/api/phone").json()

    assert json.loads(encoded[0]) == {
        "app": "agents7-ui",
        "url": url,
        "key": "k3y",
    }
    assert answer["url"] == url
    assert answer["qr"].startswith("data:image/svg+xml")
    assert "k3y" not in str(answer)


def test_says_why_when_aws_refuses(aws, client):
    answer = client.get("/api/phone")

    assert answer.status_code == 502
    assert "AWS did not answer" in answer.json()["detail"]


def test_the_backend_on_aws_does_not_offer_the_code():
    assert TestClient(shared_app).get("/api/phone").status_code == 404
