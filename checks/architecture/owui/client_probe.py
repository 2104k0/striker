"""Exercise Open WebUI's actual queue and merge functions with a controlled GET.

Pass the checkout at f8e9e6c. Requires Node 24 with built-in TypeScript support.
The tested slices are hash-pinned; no npm install, browser or service is used.
"""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import subprocess


def fragment(path, first, last, expected):
    lines = path.read_bytes().replace(b"\r\n", b"\n").splitlines(keepends=True)
    data = b"".join(lines[first - 1:last])
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Unexpected source for {path.name}:{first}-{last}")
    return data.decode("utf-8")


def run(root):
    folder = root / "src/lib/components/chat"
    chat = folder / "Chat.svelte"
    structured = folder / "Messages/structuredOutput.ts"
    code = [
        fragment(structured, 596, 811, "5e7e05e53d1779e69a33abc904324c608b297fca9d6b1e7b1cb9820656cbe423"),
        fragment(chat, 1696, 1767, "a22e47bfd218696cde655056cce026c2b573cf783a799508ce4c96a533802b29"),
        fragment(chat, 1801, 1921, "0729a3bd5d52a7b76f6fbc5d8c5b0d93ef53f1ec4e4a5016305565f5866b3c5b"),
        fragment(chat, 4386, 4405, "21346cf2cf90e0d45e7293ef8f3f1fb74724aec07142a4dac455763f31ff0e53"),
        FIXTURE,
    ]
    subprocess.run(["node", "--input-type=module-typescript", "-"],
                   input="\n".join(code), encoding="utf-8", timeout=15, check=True)


FIXTURE = r"""
import assert from "node:assert/strict";
const $chatId = "c", joinedChatId = "c", $temporaryChat = false;
const $user = {id: "u"}, runIds = ["r"], generating = true;
const chatLoadController = new AbortController();
const localStorage = {token: ""}, cachedHistory = null, loading = false;
const autoScrollToBottom = () => {}, dispatchCallOverlayAudio = () => {};
const isTemporaryChatId = () => false, navigator = {};
const clearPresence = () => { throw Error("unexpected refresh failure"); };
let chatRefresh = null, history, chat, serverContextUsage, release;
const getChatById = () => new Promise(resolve => { release = resolve; });

function snapshot(seq, text) {
  const part = {type: "output_text", text};
  const item = {id: "o", type: "message", content: [part]};
  const m = {id: "m", role: "assistant", user_id: "u", done: false,
             content: text, output: [item], meta: {run_id: "r"}};
  return {run_ids: runIds, stream_sequences: {m: seq},
          chat: {history: {currentId: "m", messages: {m}}}};
}
function delta(sequence, text) {
  const data = {type: "response.output_text.delta", item_id: "o",
                output_index: 0, content_index: 0, sequence, delta: text};
  return {chat_id: "c", message_id: "m", data: {type: "response:completion", data}};
}

for (const [seq, text, expected] of [[7, "AB", "ABC"], [6, "A", "AC"]]) {
  chat = snapshot(6, "A");
  history = chat.chat.history;
  messageStreams = {m: {chatId: "c", sequence: 6, queue: [delta(8, "C")]}};
  await drainStreamQueues("c");                    // gap, GET pending
  assert.equal(messageStreams.m.queue.length, 1);
  const pending = chatRefresh.promise;
  release(snapshot(seq, text));                     // choose snapshot version
  await pending;                                    // real merge + second drain
  messageStreams.m.queue.push(delta(7, "B"));       // delayed event
  await drainStreamQueues("c");
  const m = history.messages.m;
  assert.equal(messageStreams.m.sequence, 8);
  assert.equal(m.content, expected);
  assert.equal(m.output[0].content[0].text, expected);
  console.log("snapshot", seq, "cursor", messageStreams.m.sequence,
              "content", m.content, "structured", m.output[0].content[0].text);
}
"""

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    run(parser.parse_args().checkout)
