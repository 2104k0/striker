// Node 24. Only the dispatch decision for a saved live message, not a browser
// or network simulation. The callbacks record invocations, not rendered text.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { join } from 'node:path';
import { runInNewContext } from 'node:vm';

const file = join(process.argv[2], 'src/lib/components/chat/Chat.svelte');
const text = readFileSync(file, 'utf8').replaceAll('\r\n', '\n');
assert.equal(createHash('sha256').update(text).digest('hex'),
  '22d56d0922d3efdb67509d61e57e718fbb3df8b511c312cdadec16cde8d89de7');
const original = stripTypeScriptTypes(text.split('\n').slice(1695, 1747).join('\n'));

function stock(delivered, refresh) {
  return runInNewContext(original + '\napplySequencedCompletionEvent;', {
    $temporaryChat: false,
    isTemporaryChatId: () => false,
    refreshChat: refresh,
    responseCompletionEventHandler: delivered,
    chatCompletionEventHandler: () => assert.fail('only response:completion is under test'),
  }, { timeout: 1000 });
}

// Two readings of the *proposed* rule, not submissions or applied patches.
// In both readings, reset when the incoming id differs. First-event handling
// is either inside the conjunction in step 4, or uses the current fallback.
function proposed(delivered, refresh, keepFirstCheck) {
  let state = {};
  return async (event, message) => {
    const data = event.data.data;
    const runId = data.run_id ?? message.meta?.run_id ?? null;
    if (state.runId !== runId) {
      state.runId = runId;
      delete state.sequence;
    }
    if (message.done) {
      delete state.sequence;
      return 'skipped';
    }
    const n = typeof data.sequence === 'number' ? data.sequence : null;
    if (n !== null && (keepFirstCheck || state.sequence !== undefined)) {
      if (state.sequence !== undefined && n <= state.sequence) return 'skipped';
      if (n !== (state.sequence ?? 0) + 1) {
        refresh();
        return 'gap';
      }
      state.sequence = n;
    }
    delivered(data);
    return 'applied';
  };
}

const cases = [
  ['duplicate', [['A', 1], ['A', 1]],
    ['applied,skipped|A1|0', 'applied,applied|A1,A1|0', 'applied,skipped|A1|0']],
  ['initial gap', [['A', 2]],
    ['gap||1', 'applied|A2|0', 'gap||1']],
  ['valid continuation', [['A', 1], ['B', 1]],
    ['applied,skipped|A1|0', 'applied,applied|A1,B1|0', 'applied,applied|A1,B1|0']],
  ['old late event', [['A', 1], ['B', 1], ['A', 1]],
    ['applied,skipped,skipped|A1|0', 'applied,applied,applied|A1,B1,A1|0',
     'applied,applied,applied|A1,B1,A1|0']],
];

for (const [name, arrivals, expected] of cases) {
  const actual = [];
  for (const mode of ['stock', 'literal', 'keepFirstCheck']) {
    const accepted = [], results = [];
    let refreshes = 0;
    const delivered = data => accepted.push(data.run_id + data.sequence);
    const refresh = () => { refreshes++; };
    const apply = mode === 'stock' ? stock(delivered, refresh)
      : proposed(delivered, refresh, mode === 'keepFirstCheck');
    const message = { done: false };
    for (const [run_id, sequence] of arrivals) {
      const event = { chat_id: 'C', message_id: 'M', data: {
        type: 'response:completion',
        data: { run_id, sequence, type: 'response.output_text.delta', delta: '!' },
      }};
      results.push(await apply(event, message));
    }
    actual.push([results.join(','), accepted.join(','), refreshes].join('|'));
  }
  assert.deepEqual(actual, expected);
  console.log(name, actual);
}
