"""When can a retry have a second effect even if only one task starts?

Evaluate pinned selectors and id expressions. Represent writes by two in-memory
tables with matching primary keys. Model the proposed claim as perfect and
non-expiring, for identical requests by the same authorised actor. This is
neither a running Open WebUI service nor a test of concurrent Redis or SQL.
"""
from argparse import ArgumentParser
import ast
from hashlib import sha256
from pathlib import Path
import sqlite3
from types import SimpleNamespace
from uuid import UUID


def pinned(repo, filename, digest):
    text = (repo / "backend/open_webui" / filename).read_bytes().replace(b"\r\n", b"\n")
    if sha256(text).hexdigest() != digest:
        raise ValueError(f"Check Open WebUI f8e9e6c: {filename}")
    return ast.parse(text, filename)


def at(module, line, kind):
    node, = [n for n in ast.walk(module) if isinstance(n, kind) and n.lineno == line]
    return node


def expression(node, **values):
    return eval(compile(ast.Expression(node), "<pinned expression>", "eval"),
                {"__builtins__": {}}, values)


def check(repo):
    main = pinned(repo, "main.py", "5154780c835fab27e0e1ad9f1ee78fd661246dda73d5778d3e190e7f590728c0")
    chats = pinned(repo, "models/chats.py", "3bcb22bf95e2456ab4af16f4c2e0f069d53215a43de91e1b44eef60cf13857d2")
    messages = pinned(repo, "models/chat_messages.py", "11b4dc67efe2b20a0518ba91a542b7e18a6eac2e0552d57bcb21523252bd0e79")
    ids = pinned(repo, "utils/chat_id.py", "8e5026d3878bb60b49017f45ffb4414c2cb3b8e084d9170b5e3d70d6f5a8f7f8")
    selector = {}
    exec(compile(ids, "chat_id.py", "exec"), selector)

    new = at(main, 1240, ast.Assign).value
    allocate = at(main, 1336, ast.Assign).value
    should_save = at(main, 1411, ast.If).test
    should_run = at(main, 1886, ast.If).test
    key = at(messages, 356, ast.Call).args[0]
    assert ast.unparse(at(main, 1464, ast.Await).value.func) == "Chats.insert_new_chat"
    assert ast.unparse(at(main, 1942, ast.Await).value.func) == "create_run"
    assert ast.unparse(at(chats, 756, ast.Expr).value.func) == "ChatMessages.insert_messages"
    assert ast.unparse(at(chats, 757, ast.Await).value.func) == "session.commit"
    for table, line in ((chats, 198), (messages, 169)):
        assert "primary_key=True" in ast.unparse(at(table, line, ast.Assign))

    # A saved chat with a regular new turn uses a different path. Replay
    # only its existing-reply guard, not a continuation or a queued message.
    selection = at(main, 1590, ast.If)
    assert not expression(selection.test, assistant_message_id=None)
    assert ast.unparse(at(main, 1601, ast.Await).value.func) == "Chats.insert_chat_turn"
    guard = at(chats, 1298, ast.If)
    assert isinstance(guard.body[0], ast.Raise)
    assert ast.literal_eval(guard.body[0].exc.args[0]) == 409
    actor = SimpleNamespace(id="same-user")
    chat = SimpleNamespace(user_id=actor.id)
    kwargs = {"role": "assistant", "parentId": "parent", "user_id": actor.id}
    for state, extra, rejected in (("empty", {}, False), ("partial", {"output": ["x"]}, True),
                                   ("complete", {"done": True}, True)):
        actual = expression(guard.test, existing_reply={**kwargs, **extra}, chat=chat, user=actor,
                            user_message={"id": "parent"}, user_message_id="parent")
        assert bool(actual) == rejected
        print("saved chat, existing reply", state, "guard rejects (409)" if rejected else "passes guard")

    def replay(early):
        db = sqlite3.connect(":memory:")
        db.execute("CREATE TABLE chats (id TEXT PRIMARY KEY)")
        db.execute("CREATE TABLE replies (id TEXT PRIMARY KEY)")
        claims = set()
        starts = 0
        for n in (1, 2):
            # Retry a lost response. Same field values; no newly allocated chat id was received.
            assert expression(new, form_data={"parent_id": None})
            operation = ("same-user", "same-intent")
            if early:
                if operation in claims:
                    continue
                claims.add(operation)
            chat_id = expression(allocate, str=str, uuid4=lambda: UUID(int=n))
            assert expression(should_save, chat_id=chat_id, is_saved_chat_id=selector["is_saved_chat_id"])
            reply_key = expression(key, chat_id=chat_id, message_id="same-message")
            with db:
                db.execute("INSERT INTO chats VALUES (?)", (chat_id,))
                db.execute("INSERT INTO replies VALUES (?)", (reply_key,))
            assert expression(should_run, metadata={"session_id": "s", "chat_id": chat_id})
            if not early:
                if operation in claims:
                    continue
                claims.add(operation)
            starts += 1
        counts = db.execute("SELECT (SELECT count(*) FROM chats), (SELECT count(*) FROM replies)").fetchone()
        db.close()
        print("before allocation" if early else "at create_run", "chat/reply keys", counts, "task starts", starts)
        assert counts == ((1, 1) if early else (2, 2)) and starts == 1

    replay(False)
    replay(True)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    check(parser.parse_args().checkout.resolve(strict=True))
