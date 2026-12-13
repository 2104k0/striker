# Follow one real operation, not a feature name

Begin with the user-visible difference. Choose an input or state transition for which “supported” has a specific observable meaning. If two meanings require different mechanisms, state which one the plan must deliver; do not silently substitute the easier one.

Do not try to finish the whole design in this pass. Start at the actual entry point in this checkout. Find the selected implementation, the producer of the relevant value and the consumer that makes the result visible. Read the bodies and call sites. Check the branch or configuration that selects them: a matching type, comment, wrapper or neighbouring mode can lead to the wrong subsystem.

Once you can name the active path and first missing guarantee, continue to the next card. Reserve deeper source checks for the questions that follow. Keep a short baseline in the draft: **already happens → missing guarantee → first point where the paths must differ**, anchored to real files and symbols. Turn the decisive user promises into independent conditions with a failure observation each. In file mode declare these as Condition C1, C2, etc. in this record.

[Next card](02-ownership.md)
