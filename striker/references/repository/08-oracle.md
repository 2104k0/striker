# Prove the tests could reject the wrong design

**Source checkpoint. First use a project tool, not an edit or another card.** Open the nearest real assertion or fixture and verify what it actually observes. Check the actual lines behind a claim in the draft. If the exact definition was already checked, inspect its selector, caller or a test of the other branch. Do not repeat an uninformative read. If access is missing, qualify the premise and give the verification needed.

Which rejected design still passes the existing tests? Use a real fixture or name the smallest new one, with a specific place to add it. Never claim to have executed a planned test.

**Write a discriminating check, not a test title.** Use the input from the hard operation. Put the following in the relevant test section in the user's language:

1. Exact starting state, permitted action and the observation the implementer will assert at a real interface. State how any hidden work or side effect will be measured.
2. Expected result derived independently of the new code. Where an exact answer is unavailable, state the independent bound or relation and its assumptions. Give a defensible tolerance or a calibration procedure, not an unexplained number.
3. A specific broken implementation with **just one** relevant change. Work out its result at that same observation. If it also passes, change the input or assertion. Where a combined result can hide individual errors, check both the parts and the whole.
4. Vary one condition and follow the next operation. What must change, remain invariant or converge? Tie this to the first increment that claims the behaviour.

For example, checking total quantity in a transfer would accept doing nothing. Checking both balances still misses a duplicated audit entry. Choose an observation for each promise the user actually made. Do not copy the example into the plan.

**Edit the saved plan where needed.** Keep the smallest decisive end-to-end example and a compatibility control. Replace examples the implementer cannot reproduce. Do not let an isolated preparatory test stand in for the whole capability.

Only after checking and saving any correction, open this file alone:

[Next card](09-delivery.md)
