# What would one foreseeable requirement change touch?

Choose one future change grounded in the request, environment, or project direction. Trace its effects through the current design to the user's result. Locate where a local adjustment becomes coordinated work across components. Compare preparation now with likely adaptation cost later. Separate current evidence from predicted future needs.

1. State the changed requirement in concrete terms, including who needs it and what successful use would look like. Do not invent a future feature solely to justify extra abstraction.
2. Trace one end-to-end path through the relevant inputs, interfaces, state or storage, processing, and user-facing result. Name the component or assumption that couples the path to today's design.
3. Make two predictions. If the requirement arrives, what must change together? If it does not arrive, what does the preparation cost today? Check those predictions against existing boundaries or a small prototype when that would resolve a meaningful uncertainty.

For example, if event staff may need to check in attendees without a network connection, trace the path through local storage, synchronization, duplicate handling, and the attendance report. Evidence that the screen loads offline does not show that conflicting updates can merge safely. A seam for queued check-ins may be cheap to create now. A general synchronization framework is harder to justify if offline use is speculative and can be added later without data loss.

## Record before advancing

Write **target**, **check**, and **result** in `review-log.md`. Target the specific design choice or claim affected by the changed requirement. Check the traced path, naming current evidence and any prediction or prototype used to test it. Result must identify the first cross-component change, the consequence if the requirement arrives, and the cost of preparation if it does not. Update the user-facing body only where this concrete future condition changes what is sensible today. If the change is weakly supported and reversible, record why no added preparation is warranted.

[Next card](02.md)
