# When the reference changes the test

The developer's brief: resize very large tiled RGB TIFF files with LANCZOS under a memory limit. The pixels must match Pillow's whole-image resize, even at tile boundaries, and the existing API must keep working. The benchmark produced plans, **not** a new streaming implementation.

## One source image, two independent opens

The ordinary draft compared the candidate and reference on the same opened image. Calling the reference resize first forced Pillow to load it. In the archived probe, 198 pending TIFF tile descriptors became zero and the image's file pointer became `None`. A later call could take the fallback path and compare two ordinary, full-image results.

The reviewed plan opens the same file independently for each call. It no longer lets the reference pre-load the candidate's input. That repairs the setup, not the whole design: a separate observation is still needed to prove the streaming path ran.

## One fixture that rejects a specific shortcut

The revised plan proposed an exact pixel comparison rather than “check the edges.” The [runnable oracle](../checks/transfer/pillow/box_oracle.py) uses a real 100 × 100 tiled TIFF with RGB = (x, y, x+y), a box from (20, 20) to (80, 80), and a 10 × 10 output. Each grid below compares decoded RGB bytes with the reference on the **uncropped** input.

![Two pixel masks measured against the whole-image reference: 51 differences for crop first, zero for per-pixel local boxes.](../checks/figures/pillow-pixel-test.svg)

| Method | Pixels different | Top-left RGB |
| --- | ---: | --- |
| Reference on the original image | 0 / 100 | (22, 22, 44) |
| Crop the source before filtering | 51 / 100 | (23, 23, 46) |
| Evaluate one output pixel at a time using local boxes on the original | 0 / 100 | (22, 22, 44) |

Cropping discards samples outside the box that the filter needs. On this input, however, each output pixel spans exactly six source pixels. Matching the reference here does **not** validate coordinate handling at fractional scales. The [separate fractional-scale probe](../checks/transfer/pillow/edges.py) tests that risk. Neither probe measures production memory use.

## What the review still missed

In a worked case with a **6 MiB** limit (6,291,456 bytes), the plan accounted for 5,468,068 bytes. Adding packed filter coefficients and their bounds brings the calculation to **8,209,820 bytes**. This is a counterexample to the plan's accounting, not a measurement of a shipped implementation's peak memory.

**Reproduce the illustration:** with Pillow 11.3.0, run `python3 -B checks/transfer/pillow/box_oracle.py` and `python3 -B checks/figures/render_readme_probe.py --check` from the repository root. The latter checks every cell of the SVG.

**Original artifacts, in Russian:** [developer brief](../checks/transfer/pillow/question.md), [initial draft](../checks/transfer/pillow/f01-draft.md), [revised plan](../checks/transfer/pillow/f01.md), [memory calculation and diagnostic notes](../checks/transfer/diagnostics.md). [Back to the overview](../README.md).
