# Locate the first point where the paths must differ

Choose a concrete input or user action. What would count as success, and what easier behaviour could look like success in a demo but fail the request? Plan for the requested end state even if the first increment is smaller.

Inspect the real entry point and the active branch leading to the observable result. Start with symbol searches and a few focused reads. Do not audit all variants now. Verify the branch or configuration that selects them. A matching name, comment, wrapper or neighbouring mode can lead to the wrong subsystem.

**Stop the initial survey here.** You need the outline of one path, not every implementation detail. Leave its dependencies and failure paths for later cards. Carry forward: **already happens → missing guarantee → first point of divergence**, with file and symbol anchors. In either mode track each independent promise, the failure that would disprove it and its current status. In file mode declare these as Condition C1, C2, etc. in this record.

[Next card](02-ownership.md)
