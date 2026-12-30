# The backend on AWS

The backend can run as one AWS Lambda, so the phone app reaches it away
from home. It starts when a request arrives and stops when they stop.
The CDK app that declares it is in `infra/`; the image is
`Dockerfile.lambda`.

## What runs where

All in `eu-west-2`:

| Resource | Name | Holds |
|---|---|---|
| ECR repository | `agents7-ui-backend` | The image |
| Lambda + URL | `agents7-ui-backend` | The backend |
| DynamoDB table | `agents7-ui-chat-sessions` | Open chats |
| S3 bucket | `agents7-ui-data` | Catalog edits |
| Log group | `/aws/lambda/agents7-ui-backend` | Six months |

- **Chats** live in the table, one item per session, and expire an
  hour after the last turn. The backend rebuilds the agent from the
  item on every request.
- **Edits to the catalog** (the Reads page's feedback, saved reads,
  galanto's character facts) are written to `/tmp` on the worker and
  copied to the bucket under `catalog/`. A new worker lays the bucket's
  copies over the catalog in the image.
- **Keys** are SecureString parameters under `/agents7/ui/`. The stack
  only grants reading them.

The image carries galanto and nicks_tagger. **nicks_tagger runs on
Ollama, which is not in the cloud**, so it does not answer there until
its config names a hosted engine.

## First deploy

From the `ui/` folder, with AWS credentials for the account. The CDK
command runs in `infra/`.

1. Install the CDK app's dependencies (needs a GitLab token for the
   efaws registry in `~/.netrc`):

   ```bash
   uv sync --project infra
   ```

2. Put the keys in Parameter Store. `API_KEY` is the bearer token the
   phone sends; `OPENAI_COMPAT_API_KEY` is galanto's DeepSeek key.
   Add any other provider key the same way, named as in `.env.example`.

   ```bash
   aws ssm put-parameter --region eu-west-2 --type SecureString \
       --name /agents7/ui/API_KEY --value '<the key the phone sends>'
   aws ssm put-parameter --region eu-west-2 --type SecureString \
       --name /agents7/ui/OPENAI_COMPAT_API_KEY --value '<DeepSeek key>'
   ```

3. Create the image repository:

   ```bash
   cd infra
   cdk diff --method=template Agents7UiImageRepository
   cdk deploy Agents7UiImageRepository
   cd ..
   ```

4. Build the image and push it, tagged with the backend's version
   (`version` in `backend/pyproject.toml`). Tags cannot be overwritten,
   so each push needs a new version. Each agent is given as a tag or a
   commit that is already pushed; galanto has no tag after v0.6.6, so
   it is built from a commit of its `main`.

   ```bash
   GALANTO_REPO=<agent-galanto checkout> \
   NICKS_TAGGER_REPO=<agent-nicks_tagger checkout> \
       scripts/build_lambda_image.sh <galanto tag or commit> <nicks_tagger tag or commit>
   aws ecr get-login-password --region eu-west-2 | docker login \
       --username AWS --password-stdin \
       <account>.dkr.ecr.eu-west-2.amazonaws.com
   docker tag agents7-ui-backend:latest \
       <account>.dkr.ecr.eu-west-2.amazonaws.com/agents7-ui-backend:<version>
   docker push \
       <account>.dkr.ecr.eu-west-2.amazonaws.com/agents7-ui-backend:<version>
   ```

5. Create the function and its stores:

   ```bash
   cd infra
   cdk diff --method=template -c image_tag=<version> Agents7UiBackend
   cdk deploy -c image_tag=<version> Agents7UiBackend
   ```

   The deploy prints the function URL as `Agents7UiBackend.Url`.

6. Check it: `curl <url>api/health` answers without a key, and
   `curl -H 'Authorization: Bearer <API_KEY>' <url>api/catalog` lists
   the agents.

## Connect the phone

Open **Phone** in the desktop app, on a computer with AWS credentials for
the account, and scan its code with the agents7 app. The code holds the
function URL and the `API_KEY`. The credentials need
`lambda:GetFunctionUrlConfig` and `ssm:GetParameter`.

## Later deploys

Repeat steps 4 and 5 with the new version. The diff should show only
the function's image changing.

## The CDK library is locked at 2.273.0

`infra/uv.lock` holds `aws-cdk-lib` at 2.273.0 because the `cdk` command
installed here (2.1134.0, checked 12th December 2026) cannot read what a
newer library writes. Upgrading the command
(`npm install -g aws-cdk`) lifts that; then
`uv lock --project infra --upgrade-package aws-cdk-lib`.
