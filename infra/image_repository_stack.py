"""The ECR repository the backend's Lambda runs its image from.

Its own stack, deployed first: a Lambda can only be created from an
image that is already in the repository, so the order is this stack,
then `scripts/build_lambda_image.sh` and a push, then
`backend_stack.py`.

**The repository policy is what lets Lambda pull the image.** Lambda
pulls as the service principal `lambda.amazonaws.com`, not as the
function's role, so the grant sits on the repository. The two pull
actions are the ones AWS's documentation calls the minimum policy:
https://docs.aws.amazon.com/lambda/latest/dg/images-create.html (as
cited by the `crypto_stack` repository, which read it on 11th October
2026).

Tags are immutable, so a deployed tag always means the same image.
The repository is `RETAIN`: deleting the stack must not delete the
image the function runs.
"""

from typing import Any

from aws_cdk import ArnFormat, RemovalPolicy, Stack
from aws_cdk import aws_ecr as ecr
from aws_cdk import aws_iam as iam
from constructs import Construct

REPOSITORY_NAME = "agents7-ui-backend"

LAMBDA_PULL_ACTIONS = [
    "ecr:BatchGetImage",
    "ecr:GetDownloadUrlForLayer",
]


class ImageRepositoryStack(Stack):
    """Declares `agents7-ui-backend` and Lambda's right to pull from it."""

    def __init__(
        self, scope: Construct, construct_id: str, **kwargs: Any
    ) -> None:
        """
        :param scope: the CDK app.
        :param construct_id: the stack name.
        :param kwargs: passed to `Stack`, `env` in practice.
        """
        super().__init__(scope, construct_id, **kwargs)
        repository = ecr.Repository(
            self,
            "Repository",
            repository_name=REPOSITORY_NAME,
            image_tag_mutability=ecr.TagMutability.IMMUTABLE,
            removal_policy=RemovalPolicy.RETAIN,
        )
        repository.add_to_resource_policy(
            iam.PolicyStatement(
                sid="LambdaImagePull",
                effect=iam.Effect.ALLOW,
                principals=[  # ty: ignore[invalid-argument-type]
                    iam.ServicePrincipal("lambda.amazonaws.com")
                ],
                actions=LAMBDA_PULL_ACTIONS,
                # Only this account's own functions.
                conditions={
                    "StringLike": {
                        "aws:sourceArn": self.format_arn(
                            service="lambda",
                            resource="function",
                            resource_name="*",
                            arn_format=ArnFormat.COLON_RESOURCE_NAME,
                        )
                    }
                },
            )
        )
