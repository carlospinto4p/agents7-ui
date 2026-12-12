"""The backend on AWS Lambda, and the two stores that keep its state.

Lambda keeps nothing between requests, so the state the backend held in
memory and on disk at home moves out (the backend's `sessions.py` and
`cloud_setup.py` say how):

- **`agents7-ui-chat-sessions`**, a DynamoDB table: one item per chat
  session, removed by time-to-live on `expires_at` an hour after its
  last turn.
- **`agents7-ui-data`**, an S3 bucket: under `catalog/`, the files the
  UI writes into the catalog, which are the Reads page's feedback, saved
  reads and galanto's character facts.
- **Keys** are SecureString parameters under `/agents7/ui/`, put there
  by the owner by hand. This stack only grants reading them, so no key
  passes through the template.

The function is reached at its function URL, with response streaming so
the chat's server-sent events arrive as they are written. The URL takes
no AWS signature (`NONE`); the backend's own `API_KEY` bearer check is
what keeps strangers out, as it does at home.

**Not `efaws.cdk.constructs.lambda_image.image_function`.** That helper
always sets the image's command to a Python handler under
`awslambdaric`; this image starts uvicorn behind the Lambda Web Adapter
and has no handler. The function is declared here instead, with the same
role helper and the same log group (`RETAIN`, six months).

Every store is `RETAIN`: deleting the stack must not delete the data.

Deploy with the image tag that is in the repository:

    cdk deploy -c image_tag=<tag> Agents7UiBackend
"""

from typing import Any

from aws_cdk import (
    ArnFormat,
    CfnOutput,
    Duration,
    RemovalPolicy,
    Stack,
)
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_ecr as ecr
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from aws_cdk import aws_s3 as s3
from constructs import Construct
from efaws.cdk.constructs.lambda_image import execution_role
from image_repository_stack import REPOSITORY_NAME

FUNCTION_NAME = "agents7-ui-backend"
TABLE_NAME = "agents7-ui-chat-sessions"
BUCKET_NAME = "agents7-ui-data"
PARAMETER_PATH = "/agents7/ui"

#: Memory also sets CPU. A chat turn waits on the model, not on this.
MEMORY_MB = 1024
#: A guarded turn can make four model calls when the guard rejects a
#: reply; this leaves room for slow ones. Billing is for time used.
TIMEOUT = Duration.minutes(5)


class BackendStack(Stack):
    """Declares the function, its URL, role, log group and two stores."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        image_tag: str,
        **kwargs: Any,
    ) -> None:
        """
        :param scope: the CDK app.
        :param construct_id: the stack name.
        :param image_tag: the image to run, a tag already pushed to
            `agents7-ui-backend`.
        :param kwargs: passed to `Stack`, `env` in practice.
        """
        super().__init__(scope, construct_id, **kwargs)

        table = dynamodb.Table(
            self,
            "ChatSessions",
            table_name=TABLE_NAME,
            partition_key=dynamodb.Attribute(
                name="session_id", type=dynamodb.AttributeType.STRING
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            time_to_live_attribute="expires_at",
            removal_policy=RemovalPolicy.RETAIN,
        )

        bucket = s3.Bucket(
            self,
            "Data",
            bucket_name=BUCKET_NAME,
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            removal_policy=RemovalPolicy.RETAIN,
        )

        role = execution_role(
            self,
            "Backend",
            role_name=f"{FUNCTION_NAME}-role",
            description="The agents7 UI backend on Lambda.",
        )
        table.grant_read_write_data(role)
        bucket.grant_read_write(role, "catalog/*")
        role.add_to_policy(
            iam.PolicyStatement(
                actions=["ssm:GetParametersByPath"],
                resources=[
                    self.format_arn(
                        service="ssm",
                        resource="parameter",
                        resource_name=PARAMETER_PATH.lstrip("/"),
                        arn_format=ArnFormat.SLASH_RESOURCE_NAME,
                    ),
                    self.format_arn(
                        service="ssm",
                        resource="parameter",
                        resource_name=f"{PARAMETER_PATH.lstrip('/')}/*",
                        arn_format=ArnFormat.SLASH_RESOURCE_NAME,
                    ),
                ],
            )
        )
        # No `kms:Decrypt` grant: SecureStrings under the account's
        # default `aws/ssm` key are decrypted through SSM's own use of
        # that key. Checked on the first deploy, 12th December 2026: the
        # function read `API_KEY` with this policy. A parameter under a
        # customer-managed key would need the grant.

        log_group = logs.LogGroup(
            self,
            "BackendLogs",
            log_group_name=f"/aws/lambda/{FUNCTION_NAME}",
            retention=logs.RetentionDays.SIX_MONTHS,
            removal_policy=RemovalPolicy.RETAIN,
        )
        repository = ecr.Repository.from_repository_name(
            self, "Repository", REPOSITORY_NAME
        )
        function = lambda_.Function(
            self,
            "BackendFunction",
            function_name=FUNCTION_NAME,
            description="The agents7 UI backend, uvicorn behind the "
            "Lambda Web Adapter.",
            # The image's own command: no `cmd` or `entrypoint`.
            code=lambda_.Code.from_ecr_image(
                repository=repository, tag_or_digest=image_tag
            ),
            handler=lambda_.Handler.FROM_IMAGE,
            runtime=lambda_.Runtime.FROM_IMAGE,
            architecture=lambda_.Architecture.X86_64,
            role=role,  # ty: ignore[invalid-argument-type]
            memory_size=MEMORY_MB,
            timeout=TIMEOUT,
            log_group=log_group,
            environment={
                "CHAT_SESSIONS_TABLE": table.table_name,
                "DATA_BUCKET": bucket.bucket_name,
                "PARAMETER_PATH": PARAMETER_PATH,
            },
        )
        url = function.add_function_url(
            auth_type=lambda_.FunctionUrlAuthType.NONE,
            invoke_mode=lambda_.InvokeMode.RESPONSE_STREAM,
        )
        CfnOutput(self, "Url", value=url.url)
