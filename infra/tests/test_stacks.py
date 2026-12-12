"""Tests for the two stacks' synthesized templates.

These read what CloudFormation would be asked to create; nothing is
deployed. They check the settings the backend depends on: the names it
is configured with, the streaming URL, the key the sessions expire on,
and that every grant names its resource.
"""

import json

import pytest
from aws_cdk import App, Environment
from aws_cdk.assertions import Match, Template
from backend_stack import BUCKET_NAME, TABLE_NAME, BackendStack
from image_repository_stack import REPOSITORY_NAME, ImageRepositoryStack

ENV = Environment(account="123456789012", region="eu-west-2")


@pytest.fixture
def backend() -> Template:
    app = App()
    return Template.from_stack(
        BackendStack(app, "Backend", image_tag="0.53.0", env=ENV)
    )


@pytest.fixture
def repository() -> Template:
    app = App()
    return Template.from_stack(ImageRepositoryStack(app, "Repo", env=ENV))


# ── Image repository ───────────────────────────────────────


def test_repository_is_kept_and_immutable(repository):
    repository.has_resource(
        "AWS::ECR::Repository",
        {
            "DeletionPolicy": "Retain",
            "Properties": {
                "RepositoryName": REPOSITORY_NAME,
                "ImageTagMutability": "IMMUTABLE",
            },
        },
    )


def test_lambda_may_pull_from_the_repository(repository):
    repository.has_resource_properties(
        "AWS::ECR::Repository",
        {
            "RepositoryPolicyText": Match.object_like(
                {
                    "Statement": [
                        Match.object_like(
                            {
                                "Principal": {
                                    "Service": "lambda.amazonaws.com"
                                },
                                "Action": [
                                    "ecr:BatchGetImage",
                                    "ecr:GetDownloadUrlForLayer",
                                ],
                            }
                        )
                    ]
                }
            )
        },
    )


# ── Backend ────────────────────────────────────────────────


def test_function_runs_the_tagged_image_with_its_own_command(backend):
    function = next(
        iter(backend.find_resources("AWS::Lambda::Function").values())
    )
    props = function["Properties"]
    assert props["PackageType"] == "Image"
    assert "ImageConfig" not in props
    assert json.dumps(props["Code"]).endswith(':0.53.0"]]}}')


def test_function_is_told_where_its_state_lives(backend):
    backend.has_resource_properties(
        "AWS::Lambda::Function",
        {
            "Environment": {
                "Variables": {
                    "CHAT_SESSIONS_TABLE": Match.any_value(),
                    "DATA_BUCKET": Match.any_value(),
                    "PARAMETER_PATH": "/agents7/ui",
                }
            }
        },
    )


def test_url_streams_the_response(backend):
    backend.has_resource_properties(
        "AWS::Lambda::Url",
        {"AuthType": "NONE", "InvokeMode": "RESPONSE_STREAM"},
    )


def test_anyone_may_call_the_function_only_through_its_url(backend):
    """A public URL needs both grants; the second only via the URL."""
    backend.has_resource_properties(
        "AWS::Lambda::Permission",
        {"Action": "lambda:InvokeFunctionUrl", "Principal": "*"},
    )
    backend.has_resource_properties(
        "AWS::Lambda::Permission",
        {
            "Action": "lambda:InvokeFunction",
            "Principal": "*",
            "InvokedViaFunctionUrl": True,
        },
    )


def test_sessions_expire_on_the_attribute_the_backend_writes(backend):
    backend.has_resource(
        "AWS::DynamoDB::Table",
        {
            "DeletionPolicy": "Retain",
            "Properties": {
                "TableName": TABLE_NAME,
                "KeySchema": [
                    {"AttributeName": "session_id", "KeyType": "HASH"}
                ],
                "TimeToLiveSpecification": {
                    "AttributeName": "expires_at",
                    "Enabled": True,
                },
            },
        },
    )


def test_bucket_is_private_and_kept(backend):
    backend.has_resource(
        "AWS::S3::Bucket",
        {
            "DeletionPolicy": "Retain",
            "Properties": {
                "BucketName": BUCKET_NAME,
                "PublicAccessBlockConfiguration": {
                    "BlockPublicAcls": True,
                    "BlockPublicPolicy": True,
                    "IgnorePublicAcls": True,
                    "RestrictPublicBuckets": True,
                },
            },
        },
    )


def test_log_group_is_kept_six_months(backend):
    backend.has_resource(
        "AWS::Logs::LogGroup",
        {
            "DeletionPolicy": "Retain",
            "Properties": {
                "LogGroupName": "/aws/lambda/agents7-ui-backend",
                "RetentionInDays": 180,
            },
        },
    )


def test_no_grant_is_on_every_resource(backend):
    for policy in backend.find_resources("AWS::IAM::Policy").values():
        for statement in policy["Properties"]["PolicyDocument"]["Statement"]:
            resources = statement["Resource"]
            if not isinstance(resources, list):
                resources = [resources]
            assert "*" not in resources, statement
