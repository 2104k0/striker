# Prove the tests could reject the wrong design

Find the project's actual test harness and the nearest relevant fixture, registration or CI entry. Open it: what does it assert, what does it miss, and how would the new test be exercised? If it is unavailable or unsuitable, name the gap and propose the smallest new fixture. Do not invent an existing test or pretend to have run a planned one.

Turn the earlier discriminating input into a repeatable regression. Specify **setup → decisive action or injected fault → expected observable and independent oracle**. Which flawed design passes the easy case and fails this one? Add the user-facing check across the real boundary and a compatibility control on the old path. Where a claim is quantitative, state how error, omitted work and adverse cases would be counted.

Choose a few high-power tests, not a catalogue. Keep enough concrete detail for the implementer to write them without guessing what success means.

[Next card](09-delivery.md)
