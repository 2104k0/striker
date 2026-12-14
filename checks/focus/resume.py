"""Two reachability checks for the Open WebUI v13 plan, not a server test.

Execute only the pinned expression selecting the branch with create_run, then
replay the proposed client's gap handling for one message and one run.
"""
import argparse
import ast
from hashlib import sha256
from pathlib import Path


def has_call(node, name):
    return any(isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == name
               for c in ast.walk(node))


def dispatch(repo):
    text = (repo / "backend/open_webui/main.py").read_bytes()
    if sha256(text).hexdigest() != "5154780c835fab27e0e1ad9f1ee78fd661246dda73d5778d3e190e7f590728c0":
        raise ValueError("Check out Open WebUI f8e9e6cef585b4bb83029d717ac4bef47ddb2a28")
    endpoint, = [f for f in ast.parse(text).body if isinstance(f, ast.AsyncFunctionDef)
                 and f.name == "chat_completion"]
    route, = [n for n in endpoint.body if isinstance(n, ast.If) and has_call(n, "create_run")]
    assert route.lineno == 1886 and has_call(route, "create_run")
    assert any(has_call(n, "process_chat") for n in route.orelse)
    assert not any(has_call(n, "create_run") for n in route.orelse)
    condition = compile(ast.Expression(route.test), "main.py", "eval")
    for session, chat, expected in ((None, "c1", False), ("s", None, False), ("s", "c1", True)):
        # Set the proposed run id even on the direct path. The branch does not depend on it.
        metadata = dict(session_id=session, chat_id=chat, run_id="r1")
        fanout = bool(eval(condition, {"__builtins__": {}}, {"metadata": metadata}))
        assert fanout == expected
        print("session", session, "chat", chat, "run r1 =>", "fanout possible" if fanout else "direct")


def gap(incoming, snapshot):
    """Literal subset of owui/f13.md:116–166. Same run, nonterminal, one response."""
    cursor = 5
    assert incoming > cursor + 1
    queue = [incoming]  # onEvent:143, starts one GET. No other events arrive.
    retry = False
    if snapshot <= cursor:
        retry = bool(queue)  # onSnapshot:120–122
    else:
        cursor = snapshot  # onSnapshot:123–127
        while queue:  # drain:147–154
            head = queue[0]
            if head <= cursor:
                queue.pop(0)
            elif head > cursor + 1:
                break
            else:
                cursor = queue.pop(0)
    # The GET is now finished. No retry timer besides scheduleSnapshotRetry.
    return cursor, queue, retry


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    dispatch(parser.parse_args().repo)
    assert gap(7, 7) == (7, [], False)  # the proposed test C
    assert gap(8, 5) == (5, [8], True)  # stale, retry scheduled
    assert gap(8, 7) == (8, [], False)  # caught up
    assert gap(8, 6) == (6, [8], False)  # advanced but still missing 7
    print("cursor=5, event=8, snapshot=6 => cursor, queue, retry:", gap(8, 6))
