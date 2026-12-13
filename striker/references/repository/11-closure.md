# Could the revised plan certify the wrong result?

**Next tool: read the current `answer.md`.** Start from the actual written version, not your memory. Read the mechanism and its strongest new acceptance case. Inspect affected passages as needed. This is a challenge to your own edits.

**First, ignore the proposed algorithm.** From the stated inputs alone, derive the result a correct system owes the caller. Use an independent calculation, a simpler trusted reference, or a step-by-step history. List any missing initial condition or authority. Do not assume the proposed shortcut is correct merely because the current implementation does it.

**Now walk the proposed change through the same case.** Use only information available at each step. For interacting components, match unknowns to rules, carry every effect through exactly once and use a consistent reference and time of observation. For multiple actors, make the competing change the last action before or after a handoff, with no later activity to repair the result. For a transformation, check that earlier steps have not already discarded the needed distinction. Continue into the next operation, not just the instant of change.

**Try to pass the written test with one necessary operation removed or applied too late.** Work out the exact value the named assertion sees in both versions. Is the difference observable, or does the test accidentally accept the broken version or reject the correct one? Inspect a real dependency if the answer rests on its behaviour. Check failure, compatibility and recovery against this same rule.

**Repair the actual file.** When the two derivations disagree, fix the mechanism or the wrong premise. Never redefine success to match the implementation. Replace an unreliable assertion with one that can distinguish the outcomes. If unresolved, mark the unproven part and give the smallest independent experiment needed before enabling it. Check every other mention of the changed rule, including earlier summaries, later steps and fallback decisions. Preserve the useful original detail, not a conflicting second specification.

Then open the final card from the route table alone, on a fresh turn.
