"""CDK app entry point: the agents7 UI backend on AWS.

Two stacks, deployed in this order (`docs/aws.md` has the commands):

- `image_repository_stack.py`: the ECR repository the image is pushed
  to. It has to hold an image before the function can be created.
- `backend_stack.py`: the Lambda, its URL, role and log group, the
  chat sessions table and the data bucket. Needs `-c image_tag=<tag>`.
"""

import os

from aws_cdk import App, Environment
from backend_stack import BackendStack
from image_repository_stack import ImageRepositoryStack

REGION = "eu-west-2"

app = App()
env = Environment(
    account=os.environ.get("CDK_DEFAULT_ACCOUNT"), region=REGION
)
ImageRepositoryStack(app, "Agents7UiImageRepository", env=env)
image_tag = app.node.try_get_context("image_tag")
if image_tag:
    BackendStack(app, "Agents7UiBackend", image_tag=image_tag, env=env)
app.synth()
