# Work through the hardest operation behind the interface

An architecture is not complete if the difficult part is just a new component named after the problem. Choose the most consequential behaviour the user requested, not the easiest first delivery. **Inspect the current mechanism it would replace or interact with**, including a downstream assumption that could invalidate the change.

Work one nontrivial operation all the way through. What is known at entry, what remains to be determined, which algorithm or protocol determines it, and how does the result affect the original owner and other participants? Spell out the dependency order, how feedback or simultaneous dependencies are resolved, where state changes, and what must not also run. If the old implementation assumes a simpler model, specify which part is bypassed, adapted, or explicitly unsupported. Replaying a summary through the old update may not reproduce the original behaviour.

Give the reader the key update in a few concrete steps, a transition, equation, or pseudocode with defined inputs. Include a case where merely wiring together the new types would fail. If correctness depends on an open technical choice, make a defensible provisional choice and give the smallest test that could overturn it.

[Next card](06-failure.md)
