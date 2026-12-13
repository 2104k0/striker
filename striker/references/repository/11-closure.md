# Could another engineer execute the difficult case from this plan?

Take the **first increment claimed to meet the whole request**. Assume all simpler work has shipped. Now remove any helper, guarantee or extra information your proposed interface does not actually supply. Perform the decisive operation using only what remains. A label such as “sync”, “integrate”, “resolve conflicts” or “call the solver” cannot supply a missing rule.

For each required outcome, find the input, the rule producing it and the exact point where it becomes usable. Use the kind of proof the change needs:

- **Coupled calculations.** List the independent unknowns and match them to equations or update rules. A balance law may constrain a total without determining its parts. Do not prescribe an input that the system must solve for. Identify interactions and boundary conditions, solve the smallest coupled case, then use its result for the following step. All quantities derived from the same state must see a consistent version, including previously derived inputs and secondary effects.
- **Shared work.** This includes observers resuming work or changing instances. Draw a short timeline for two participants. Identify the operation, ownership, the condition that makes transfer effective and the authoritative state visible then. Put the **last** change just before and just after this point. Prove neither schedule can omit or repeat an effect, even when an older action completes late. Check completion and errors separately: do they pass through the same guard? Who may still observe, mutate or stop the work? A monotonic counter can skip an item and remain monotonic. Compare the exact required outcomes, not just the counters.
- **Transformations.** Follow a small adversarial input through every stage. Can an earlier stage discard information the later one needs? If two results are individually correct, what ensures their combination is correct? Show the expected result when interrupted or when a resource fills up.

**Next tool: check a real dependency.** Inspect the upstream producer, downstream consumer or test that could contradict this execution. If it does, fix the mechanism and acceptance case together. Do not defer a necessary rule to an optional phase. Keep the executable case and its prediction for the final plan. If the interface is unverified, name precisely what to check and how each outcome changes the design.

Then complete any explicitly queued directions. Open the final card from the route table **alone on a new turn**, not in parallel with project tools.
