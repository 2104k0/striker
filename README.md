# Striker

A planning skill for Codex and OpenCode. Describe the feature you want, what must keep working, and how you will judge the result. One model writes its ordinary plan first, then checks it against the code. It revises the **plan**, not the project.

[Setup](docs/guide.md) · [Benchmark data](checks/figures/README.md) · [Next experiments](docs/experiments.md)

## What a review caught

A Pillow developer wants to resize a tiled TIFF without loading it all into memory. The first plan ran the reference resize on **the same image** as the candidate. That loaded the pixels early: two calls to the old path could agree and make a broken implementation look correct.

The revision opened two independent images. It also added this 10 × 10 test. A marked square means the output pixel disagrees with the reference.

![Cropping before filtering changes 51 of 100 pixels. Evaluating each output pixel with a local box changes none on the same input.](checks/figures/pillow-pixel-test.svg)

The test catches the first shortcut, not the second. The revised plan also still misses its **6 MiB** memory budget. [Read the worked example](docs/pillow-case.md).

## Does it beat ordinary planning?

![Revised plan minus independent plain plan, scored out of 20. Original series: JSBSim +1.42, Open WebUI −2.50, ripgrep +0.58, HTTPX missing. Longer-timeout series: ripgrep +1.92, HTTPX +1.42. Fresh CLI: pytest +2.50, Pillow +2.83.](checks/figures/review-vs-plain.svg)

Across the two fresh projects, scores were **11.00 → 12.17 → 13.67 / 20**: independent plain answer, actual draft, revised draft. Draft plus review used **4.86×** the recorded tokens of plain planning, including cache reads; one control request had no usage record. Only **1 of 4** fresh CLI attempts passed end to end. A second produced a file without final readback; two stopped. These runs do not establish a general advantage. [Scores and costs](checks/figures/README.md).

## Try it on your repository

**Codex:** copy the whole [skill directory](striker/) to `.agents/skills/striker/`, start a new session, and allow a private scratch file outside the project:

```text
$striker Plan crash-safe autosave for this game. Old saves must still load.
If a write is interrupted, the previous save must survive. Give me the
first shippable change and a test that catches data loss. Plan only.
```

**OpenCode CLI 1.19.6 (Linux):** from the target project, set `STRIKER` to a separate Striker checkout and `MODEL` to your configured provider/model ID.

```sh
python3 -B "$STRIKER/checks/draft-first/run_opencode.py" \
  --model "$MODEL" 'Plan crash-safe autosave in this repository. No code changes.'
```

Add `--check-only` to check skill discovery without a model call. The launcher fails discovery on OpenCode 2.6.7. A real run sends inspected source to your configured model. [Full setup and permissions](docs/guide.md).
