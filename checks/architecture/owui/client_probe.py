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
        fragment(chat, 1923, 1950, "883a5512bd6ca2d27575099dc0850317b1291440e52ee112c0cc8590166cf043"),
        fragment(chat, 2439, 2494, "2461f9a76a987fdaf4df1c72e8d02989c165ef063bab2402687ac87815242979"),
        fragment(chat, 4386, 4405, "21346cf2cf90e0d45e7293ef8f3f1fb74724aec07142a4dac455763f31ff0e53"),
        FIXTURE,
    ]
    subprocess.run(["node", "--input-type=module-typescript", "-"],
                   input="\n".join(code), encoding="utf-8", timeout=15, check=True)


FIXTURE = r"""
import assert from "node:assert/strict";
const $chatId = "c", $temporaryChat = false;
const $user = {id: "u"}, generating = true;
let joinedChatId = "c", runIds = ["r"], joinAck, roomJoined;
const $socket = {id: "new", connected: true, emit(name, event, callback) {
  assert.equal(name, "events:chat");
  assert.equal(event.data.type, "join");
  joinAck = callback;                              // transport controls ACK timing
}};
const clearTyping = () => {}, getRunIdsByChatId = async () => ({run_ids: ["r"]});
const chatLoadController = new AbortController();
const localStorage = {token: ""}, cachedHistory = null, loading = false;
const autoScrollToBottom = () => {}, dispatchCallOverlayAudio = () => {};
const isTemporaryChatId = () => false, navigator = {};
const clearPresence = () => {};
let chatRefresh = null, history, chat, serverContextUsage, release;
let getChatById = () => new Promise(resolve => { release = resolve; });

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

// Same saved chat, same one update between initial GET and entering the room.
// Only vary whether the already-started GET resolves before or after join ACK.
for (const ackFirst of [false, true]) {
  chat = snapshot(6, "A");
  history = chat.chat.history;
  messageStreams = {m: {chatId: "c", sequence: 6, queue: []}};
  let latest = snapshot(6, "A"), gets = 0;
  getChatById = () => {
    const captured = latest;
    gets++;
    return new Promise(resolve => { release = () => resolve(captured); });
  };
  await handleSocketConnect();                      // actual join and first GET
  assert.equal(roomJoined, false);
  assert.equal(gets, 1);
  const old = chatRefresh.promise;
  latest = snapshot(7, "AB");                       // no later event to expose the gap
  if (ackFirst) {
    joinAck(true);
    assert.equal(chatRefresh.promise, old);
    release();
    await old;
  } else {
    release();
    await old;
    joinAck(true);
    const fresh = chatRefresh.promise;
    release();
    await fresh;
  }
  assert.equal(roomJoined, true);
  assert.equal(gets, ackFirst ? 1 : 2);
  assert.equal(messageStreams.m.sequence, ackFirst ? 6 : 7);
  assert.equal(history.messages.m.content, ackFirst ? "A" : "AB");
  console.log(ackFirst ? "ACK then GET" : "GET then ACK", "GETs", gets,
              "cursor", messageStreams.m.sequence, "content", history.messages.m.content);
}
"""

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    run(parser.parse_args().checkout)
