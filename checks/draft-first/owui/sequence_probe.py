"""Run the v12 example and a duplicate through hash-pinned Open WebUI client code.

Requires Node 24, no npm install. Uses the real dispatcher and both handlers;
controlled messages omit browser effects, transport, storage and other users.
"""
from argparse import ArgumentParser
from pathlib import Path
import subprocess

from snapshot_probe import excerpt


def run(repo):
    folder = repo / "src/lib/components/chat"
    output = folder / "Messages/structuredOutput.ts"
    chat = folder / "Chat.svelte"
    h1 = "684db8c663fce73c82f8d63eee81c910961bc91dcf329725ef7aac7c87f5f342"
    h2 = "22d56d0922d3efdb67509d61e57e718fbb3df8b511c312cdadec16cde8d89de7"
    code = [excerpt(output, h1, a, b) for a, b in ((131, 140), (160, 162), (588, 811))]
    code.extend(excerpt(chat, h2, a, b) for a, b in ((1696, 1747), (4386, 4548)))
    subprocess.run(["node", "--input-type=module-typescript", "-"],
                   input="\n".join(code + [FIXTURE]), encoding="utf-8", timeout=15, check=True)


FIXTURE = r"""
import assert from "node:assert/strict";
const navigator = {}, bridge = null, dispatchCallOverlayAudio = () => {};
let history;
const out = text => [{type:"message", content:[{type:"output_text", text}]}];
for (const [seq, numbered, repeats, expected] of [
  [4, false, 1, "AC"], [6, false, 1, "BC"],
  [4, false, 2, "ACC"], [4, true, 2, "AC"]
]) {
  const m = {id:"m", output:out("A"), content:"A", done:false};
  history = {messages:{m}};
  messageStreams = {m:{chatId:"c", sequence:5, queue:[]}};
  const apply = (type, data) => applySequencedCompletionEvent({
    chat_id:"c", message_id:"m", data:{type, data}
  }, history.messages.m);
  await apply("chat:completion", {sequence:seq, output:out("B")});
  for (let i=0; i<repeats; i++) {
    await apply("response:completion", {
      type:"response.output_text.delta", delta:"C", output_index:0,
      ...(numbered ? {sequence:6} : {})
    });
  }
  const text = getOutputText(history.messages.m.output);
  assert.equal(text, expected);
  assert.equal(history.messages.m.content, expected);
  console.log("snapshot", seq, "delta sequence", numbered ? 6 : "none",
              "deliveries", repeats, "text", text);
}
"""

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    run(parser.parse_args().checkout)
