"""The QR code that connects the phone app to the backend on AWS.

Only the desktop app serves this (`desktop.py` adds the route): it reads
the address and the key with this computer's own AWS credentials.
"""

import json

from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/api/phone", tags=["phone"])

# As `infra/backend_stack.py` and `docs/aws.md` name them.
REGION = "eu-west-2"
FUNCTION_NAME = "agents7-ui-backend"
KEY_PARAMETER = "/agents7/ui/API_KEY"


def _connection() -> dict[str, str]:
    """Read where the backend on AWS is and the key it asks for.

    :return: The `url` and the `key`.
    """
    import boto3

    where = boto3.client(
        "lambda", region_name=REGION
    ).get_function_url_config(FunctionName=FUNCTION_NAME)
    key = boto3.client("ssm", region_name=REGION).get_parameter(
        Name=KEY_PARAMETER, WithDecryption=True
    )
    return {
        "url": where["FunctionUrl"].rstrip("/"),
        "key": key["Parameter"]["Value"],
    }


@router.get("")
def phone_code() -> dict[str, str]:
    """The code to scan, as an image, and the address it holds.

    The phone app reads the code in `ConnectionCode.kt` of agents7-kotlin.

    :return: `url` and `qr`, an SVG data URI.
    :raises HTTPException: If AWS does not give the address or the key.
    """
    import segno
    from botocore.exceptions import BotoCoreError, ClientError

    try:
        connection = _connection()
    except (BotoCoreError, ClientError) as exc:
        raise HTTPException(502, f"AWS did not answer: {exc}") from exc
    code = segno.make(
        json.dumps({"app": "agents7-ui", **connection}), micro=False
    )
    return {
        "url": connection["url"],
        "qr": code.svg_data_uri(dark="#000", light="#fff", border=4),
    }
