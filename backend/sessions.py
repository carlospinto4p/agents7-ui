"""Where chat sessions live between requests.

Two stores, chosen once at import by `make_store`:

- `MemorySessions` keeps the live chatter object. Right for a backend
  that is one long-running process, which is how it runs on a
  computer or in Compose.
- `DynamoSessions` keeps what the session was started with, its
  history and its transcript in one DynamoDB item, and rebuilds the
  chatter on every request. Right for AWS Lambda, where a request may
  land on a fresh worker that has never seen the session. The rebuild
  hands the chatter its history through `from_yaml`'s `memory` /
  `conversation_id` overrides (agents7 9.28.0), which is the
  framework's own way of keeping a conversation that is rebuilt each
  turn.

Both expire a session an hour after it was last written.
"""

import asyncio
import json
import os
import time
import uuid
from collections.abc import Callable
from typing import Any

from agents7.agents.memory import MemoryBackend
from fastapi import HTTPException

#: Seconds a session lives after its last write.
SESSION_TTL = 3600


class _StartRateLimit:
    """At most `max_starts` new sessions per client per window.

    Kept in the process even on Lambda, where it limits one worker
    rather than the whole backend; it is a guard against a runaway
    client, not an accounting of usage.
    """

    def __init__(self, max_starts: int = 20, window: int = 60) -> None:
        self.max_starts = max_starts
        self.window = window
        self._counts: dict[str, tuple[int, float]] = {}

    def check(self, client_ip: str) -> None:
        """Count one start for *client_ip*.

        :param client_ip: The caller's address.
        :raises HTTPException: 429 past the limit.
        """
        now = time.monotonic()
        count, window_start = self._counts.get(client_ip, (0, now))
        if now - window_start > self.window:
            count, window_start = 0, now
        count += 1
        self._counts[client_ip] = (count, window_start)
        if count > self.max_starts:
            raise HTTPException(
                status_code=429, detail="Too many session requests"
            )


class MemorySessions:
    """Sessions held in this process, as live chatter objects."""

    _CLEANUP_INTERVAL = 300

    def __init__(self) -> None:
        self._sessions: dict[str, object] = {}
        self._transcripts: dict[str, object] = {}
        self._session_times: dict[str, float] = {}
        self._rate = _StartRateLimit()

    def check_start_rate(self, client_ip: str) -> None:
        self._rate.check(client_ip)

    def history_overrides(self, session_id: str) -> dict[str, Any]:
        """`from_yaml` overrides for a new session: none here.

        The chatter object outlives the request, so it keeps its own
        history.
        """
        return {}

    def evict_expired(self) -> None:
        now = time.monotonic()
        expired = [
            sid
            for sid, t in self._session_times.items()
            if now - t > SESSION_TTL
        ]
        for sid in expired:
            self.delete(sid)

    async def run_periodic_cleanup(self) -> None:
        """Evict expired sessions on a fixed interval until cancelled."""
        while True:
            await asyncio.sleep(self._CLEANUP_INTERVAL)
            self.evict_expired()

    def create(
        self,
        chatter: object,
        transcript: object | None = None,
        *,
        spec: dict[str, Any] | None = None,
        session_id: str | None = None,
    ) -> str:
        """Store a new session.

        :param chatter: The live chatter.
        :param transcript: What the session has said so far.
        :param spec: What the session was started with; unused here,
            accepted so both stores take the same call.
        :param session_id: The id to use, or None for a new one.
        :return: The session id.
        """
        session_id = session_id or str(uuid.uuid4())
        self._sessions[session_id] = chatter
        if transcript is not None:
            self._transcripts[session_id] = transcript
        self._session_times[session_id] = time.monotonic()
        return session_id

    def get(self, session_id: str) -> object | None:
        return self._sessions.get(session_id)

    def transcript(self, session_id: str) -> object | None:
        """What this session has said so far, or None if untracked."""
        return self._transcripts.get(session_id)

    def save_transcript(self, session_id: str, transcript: object) -> None:
        """Nothing to do: the transcript object is the stored one."""

    def delete(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)
        self._transcripts.pop(session_id, None)
        self._session_times.pop(session_id, None)


class _ItemHistory(MemoryBackend):
    """A chatter's history, kept in its session's DynamoDB item."""

    def __init__(self, table: Any) -> None:
        self._table = table

    def load(self, conversation_id: str) -> list[dict[str, str]]:
        item = self._table.get_item(Key={"session_id": conversation_id}).get(
            "Item"
        )
        if not item or "history" not in item:
            return []
        return json.loads(item["history"])

    def save(
        self, conversation_id: str, messages: list[dict[str, str]]
    ) -> None:
        self._table.update_item(
            Key={"session_id": conversation_id},
            UpdateExpression="SET history = :h, expires_at = :e",
            ExpressionAttributeValues={
                ":h": json.dumps(messages, ensure_ascii=False),
                ":e": _expiry(),
            },
        )

    def clear(self, conversation_id: str) -> None:
        self._table.update_item(
            Key={"session_id": conversation_id},
            UpdateExpression="REMOVE history",
        )

    def list_conversations(self) -> list[str]:
        """Not supported: a table of sessions is not browsed."""
        return []


def _expiry() -> int:
    """The epoch second a session written now expires at."""
    return int(time.time()) + SESSION_TTL


class DynamoSessions:
    """Sessions in a DynamoDB table, the chatter rebuilt each request.

    One item per session, keyed by ``session_id``: ``spec`` (what
    `build` needs to rebuild the chatter), ``transcript``, ``history``
    (written by the chatter itself through `_ItemHistory`), all JSON
    strings, and ``expires_at`` for the table's time to live. Time to
    live deletes lazily, so an expired item is also refused on read.

    A DynamoDB item holds at most 400 KB, which a session reaches after
    a few hundred turns; past that a write fails and the turn reports
    an error.

    :param table: A boto3 ``Table`` resource.
    :param build: Rebuilds a chatter from a spec and the `from_yaml`
        overrides that give it its history.
    :param load_transcript: Turns a stored transcript dict back into
        the router's transcript object.
    """

    def __init__(
        self,
        table: Any,
        build: Callable[[dict[str, Any], dict[str, Any]], object],
        load_transcript: Callable[[dict[str, Any]], object],
    ) -> None:
        self._table = table
        self._build = build
        self._load_transcript = load_transcript
        self._history = _ItemHistory(table)
        self._rate = _StartRateLimit()

    def check_start_rate(self, client_ip: str) -> None:
        self._rate.check(client_ip)

    def history_overrides(self, session_id: str) -> dict[str, Any]:
        """`from_yaml` overrides that keep the history in the table."""
        return {"memory": self._history, "conversation_id": session_id}

    def evict_expired(self) -> None:
        """Nothing to do: the table's time to live removes items."""

    async def run_periodic_cleanup(self) -> None:
        """Nothing to run: the table's time to live removes items."""

    def create(
        self,
        chatter: object,
        transcript: object | None = None,
        *,
        spec: dict[str, Any] | None = None,
        session_id: str | None = None,
    ) -> str:
        """Store a new session.

        :param chatter: The chatter, built with `history_overrides`.
        :param transcript: What the session has said so far.
        :param spec: What `build` needs to rebuild the chatter.
        :param session_id: The id `history_overrides` was given.
        :return: The session id.
        :raises ValueError: Without a spec or an id.
        """
        if spec is None or session_id is None:
            raise ValueError("A stored session needs its spec and its id")
        item = {
            "session_id": session_id,
            "spec": json.dumps(spec, ensure_ascii=False),
            "expires_at": _expiry(),
        }
        if transcript is not None:
            item["transcript"] = _dump(transcript)
        self._table.put_item(Item=item)
        return session_id

    def _item(self, session_id: str) -> dict[str, Any] | None:
        item = self._table.get_item(Key={"session_id": session_id}).get(
            "Item"
        )
        if not item or int(item.get("expires_at", 0)) < time.time():
            return None
        return item

    def get(self, session_id: str) -> object | None:
        item = self._item(session_id)
        if item is None:
            return None
        spec = json.loads(item["spec"])
        return self._build(spec, self.history_overrides(session_id))

    def transcript(self, session_id: str) -> object | None:
        item = self._item(session_id)
        if item is None or "transcript" not in item:
            return None
        return self._load_transcript(json.loads(item["transcript"]))

    def save_transcript(self, session_id: str, transcript: object) -> None:
        self._table.update_item(
            Key={"session_id": session_id},
            UpdateExpression="SET transcript = :t, expires_at = :e",
            ExpressionAttributeValues={
                ":t": _dump(transcript),
                ":e": _expiry(),
            },
        )

    def delete(self, session_id: str) -> None:
        self._table.delete_item(Key={"session_id": session_id})


def _dump(transcript: object) -> str:
    """A transcript as the JSON string an item stores."""
    return json.dumps(transcript.to_dict(), ensure_ascii=False)


def make_store(
    build: Callable[[dict[str, Any], dict[str, Any]], object],
    load_transcript: Callable[[dict[str, Any]], object],
) -> MemorySessions | DynamoSessions:
    """The store this process uses.

    `DynamoSessions` when ``CHAT_SESSIONS_TABLE`` names a table,
    `MemorySessions` otherwise.

    :param build: Passed to `DynamoSessions`.
    :param load_transcript: Passed to `DynamoSessions`.
    :return: The store.
    """
    table_name = os.getenv("CHAT_SESSIONS_TABLE")
    if not table_name:
        return MemorySessions()
    import boto3

    table = boto3.resource("dynamodb").Table(table_name)
    return DynamoSessions(table, build, load_transcript)
