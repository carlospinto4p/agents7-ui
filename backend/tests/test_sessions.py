"""Tests for sessions kept in DynamoDB, the chatter rebuilt per request.

DynamoDB is the boundary here, so it is moto's in-process fake; the
router, the session store and the framework's chatter are all real.
The LLM call is mocked at `LLMEngine.chat`, the framework's own
boundary with the provider.
"""

import asyncio
import json
import time
from unittest.mock import patch

import boto3
import pytest
from agents7.llm import LLMEngine
from moto import mock_aws
from routers import chat as chat_mod
from routers.chat import _build_chatter, _Transcript
from sessions import DynamoSessions, MemorySessions, make_store

_CONFIG = """\
name: dyn-agent
version: 1
agent_type: chatter
engine:
    provider: ollama
    model: qwen3
system_prompt: |
    Hablas con $nick.
context_params:
    nick:
        default: "ella"
        description: The other person's nickname
"""


class _Request:
    def __init__(self, body):
        self._body = body
        self.client = None

    async def json(self):
        return self._body


def _reply(text: str) -> dict:
    return {
        "role": "assistant",
        "response": text,
        "thinking": None,
        "metrics": {"tokens": 10, "prompt_tokens": 5, "total_duration": 0.1},
    }


@pytest.fixture
def table():
    """An empty sessions table in moto's fake DynamoDB."""
    with mock_aws():
        resource = boto3.resource("dynamodb", region_name="eu-west-2")
        yield resource.create_table(
            TableName="sessions",
            KeySchema=[{"AttributeName": "session_id", "KeyType": "HASH"}],
            AttributeDefinitions=[
                {"AttributeName": "session_id", "AttributeType": "S"}
            ],
            BillingMode="PAY_PER_REQUEST",
        )


@pytest.fixture
def dynamo_store(table, tmp_path, monkeypatch):
    """The chat router on a DynamoDB store, over a one-agent catalog."""
    import routers.catalog as catalog_mod

    path = tmp_path / "dyn_agent/config.yml"
    path.parent.mkdir(parents=True)
    path.write_text(_CONFIG, encoding="utf-8")
    monkeypatch.setattr(catalog_mod, "CATALOG_PATH", tmp_path)
    store = DynamoSessions(table, _build_chatter, _Transcript.from_dict)
    monkeypatch.setattr(chat_mod, "_store", store)
    return store


def _start(body: dict) -> str:
    result = asyncio.run(chat_mod.start_chat("dyn-agent", _Request(body)))
    return result["session_id"]


def _say(session_id: str, message: str) -> dict:
    return asyncio.run(
        chat_mod.send_message(session_id, _Request({"message": message}))
    )


# ── Round trip through the router ──────────────────────────


@patch.object(LLMEngine, "chat")
def test_second_turn_sees_the_first(mock_chat, dynamo_store):
    mock_chat.side_effect = [_reply("Hola"), _reply("Bien")]
    sid = _start({})

    _say(sid, "Buenas")
    _say(sid, "Qué tal")

    sent = mock_chat.call_args_list[1].kwargs["messages"]
    assert [m["content"] for m in sent[1:]] == ["Buenas", "Hola", "Qué tal"]


@patch.object(LLMEngine, "chat")
def test_context_survives_the_rebuild(mock_chat, dynamo_store):
    mock_chat.return_value = _reply("Hola")
    sid = _start({"context": {"nick": "Monica28"}})

    _say(sid, "Buenas")

    system = mock_chat.call_args.kwargs["messages"][0]["content"]
    assert system.strip() == "Hablas con Monica28."


@patch.object(LLMEngine, "chat")
def test_transcript_keeps_every_turn(mock_chat, dynamo_store):
    mock_chat.side_effect = [_reply("Hola"), _reply("Bien")]
    sid = _start({})

    _say(sid, "Buenas")
    _say(sid, "Qué tal")

    turns = dynamo_store.transcript(sid).turns
    assert [(t.prompt, t.reply) for t in turns] == [
        ("Buenas", "Hola"),
        ("Qué tal", "Bien"),
    ]


def test_ended_session_is_gone(dynamo_store):
    sid = _start({})

    chat_mod.end_session(sid)

    assert dynamo_store.get(sid) is None


# ── Store behaviour ────────────────────────────────────────


def test_expired_item_is_refused_before_ttl_deletes_it(dynamo_store, table):
    sid = _start({})
    table.update_item(
        Key={"session_id": sid},
        UpdateExpression="SET expires_at = :e",
        ExpressionAttributeValues={":e": int(time.time()) - 1},
    )

    assert dynamo_store.get(sid) is None


def test_unknown_session_is_none(dynamo_store):
    assert dynamo_store.get("no-such-session") is None


def test_create_needs_spec_and_id(table):
    store = DynamoSessions(table, _build_chatter, _Transcript.from_dict)

    with pytest.raises(ValueError):
        store.create(object())


def test_item_stores_the_spec_as_json(dynamo_store, table):
    sid = _start({"context": {"nick": "Ana"}})

    item = table.get_item(Key={"session_id": sid})["Item"]

    assert json.loads(item["spec"]) == {
        "agent": "dyn-agent",
        "provider": "",
        "model": "",
        "context": {"nick": "Ana"},
    }


# ── make_store ─────────────────────────────────────────────


def test_make_store_is_in_memory_without_a_table(monkeypatch):
    monkeypatch.delenv("CHAT_SESSIONS_TABLE", raising=False)

    store = make_store(_build_chatter, _Transcript.from_dict)

    assert isinstance(store, MemorySessions)


def test_make_store_uses_the_named_table(monkeypatch, table):
    monkeypatch.setenv("CHAT_SESSIONS_TABLE", "sessions")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "eu-west-2")

    store = make_store(_build_chatter, _Transcript.from_dict)

    assert isinstance(store, DynamoSessions)
