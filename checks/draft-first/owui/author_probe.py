"""Check the v12 pilot's proposed shared-turn reproduction on known fake records.

Only runs hash-pinned methods in isolation. The permission precondition is true;
the stand-in for the database records the writes. No routes, SQL or transport.
"""
from argparse import ArgumentParser
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch

from snapshot_probe import excerpt


class Records:
    def __init__(self):
        self.writes = {}

    async def get_messages_map_by_message_ids(self, chat_id, ids, db):
        assert chat_id == "c" and ids == ["q", "a"]
        return {}

    async def upsert_message(self, mid, chat_id, actor, data, db):
        assert chat_id == "c"
        self.writes[mid] = (actor, dict(data))


class Context:
    def __init__(self):
        self.chat = SimpleNamespace(user_id="owner", current_message_id=None)

    async def has_chat_access(self, chat_id, user, permission):
        return chat_id == "c" and user.id == "member" and permission == "write"

    @asynccontextmanager
    async def _chat_transaction(self, chat_id):
        yield object(), self.chat

    def _clean_null_bytes(self, obj):
        return obj  # fixture contains no nulls


def methods(repo, db):
    src = repo / "backend/open_webui/models/chats.py"
    expected = "3bcb22bf95e2456ab4af16f4c2e0f069d53215a43de91e1b44eef60cf13857d2"
    fragments = [(623, 638), (1188, 1253), (1280, 1366), (2046, 2053)]
    code = "class ChatTable(Context):\n" + "".join(excerpt(src, expected, a, b) for a, b in fragments)
    scope = {"Context": Context, "ChatMessages": db, "time": time}
    exec(compile(code, "<checked methods>", "exec"), scope)
    return scope["ChatTable"]()


async def run(repo):
    db = Records()
    table = methods(repo, db)
    member = SimpleNamespace(id="member", name="Member")
    q = {"id": "q", "content": "question"}
    a = {"message_id": "a", "model_id": "model", "modelName": "Model", "meta": {"run_id": "r"}}
    with patch.dict(sys.modules, {"fastapi": SimpleNamespace(HTTPException=RuntimeError)}):
        turn = await table.insert_chat_turn("c", member, q, [a])
    author, reply = db.writes["a"]
    assert reply == turn["messages"]["a"] and author == reply["user_id"] == "member"
    table.chat.chat = {"history": turn}
    for legacy in (False, True):
        if legacy:
            del turn["messages"]["a"]["user_id"]  # control: omit the field deliberately
        actual = [who for who in ("owner", "member")
                  if await table.filter_run_ids_by_user_id(table.chat, who, ["r"]) == ["r"]]
        print("Without user_id:" if legacy else "Ordinary turn:", actual)
        assert actual == (["owner"] if legacy else ["member"])


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    asyncio.run(run(parser.parse_args().checkout))
