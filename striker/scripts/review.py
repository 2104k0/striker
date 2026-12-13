#!/usr/bin/env python3
"""Check Striker's recorded route and receipts without editing either file."""

import argparse
import re
from pathlib import Path

FULL = ("framing", "viability", "tradeoffs", "evolution")
# A removed or malformed Next link must not silently shorten the route.
# Change these counts deliberately when adding or retiring a linked card.
CARD_COUNTS = {
    "framing": 5, "viability": 5, "tradeoffs": 3, "evolution": 4,
    "repository": 13, "decision": 4, "compact": 2, "final": 1,
}
KEYS = tuple(CARD_COUNTS)
REPOSITORY_CHAIN = (
    "repository/01-path.md",
    "repository/02-ownership.md",
    "repository/02b-inputs.md",
    "repository/03-invariant.md",
    "repository/04-rival.md",
    "repository/05-contract.md",
    "repository/05b-operation.md",
    "repository/06-failure.md",
    "repository/07-resources.md",
    "repository/08-oracle.md",
    "repository/09-delivery.md",
    "repository/10-objection.md",
    "repository/11-closure.md",
)
FINAL = "final-review.md"
DECISION_START = "decision/01-boundary.md"
CONDITIONS_CARD = "01-framing/05-critical-conditions.md"
CONDITION_ID = re.compile(r"C[1-9][0-9]*")
CONDITION_STATES = ("supported", "conditional", "recheck")
ENTRY = re.compile(
    r"^\|\s*([a-z]+)\s*\|[^|\n]*\|\s*\[[^\]\n]+\]\(references/([^)\n]+)\)\s*\|[ \t]*$",
    re.MULTILINE,
)
NEXT = re.compile(r"^\[Next card\]\(([^)\n]+)\)[ \t]*$", re.MULTILINE)
SECTION = re.compile(r"^##[ \t]+(.+)$", re.MULTILINE)
STATUSES = ("confirmed", "corrected", "unresolved", "not-applicable")
BASES = ("observed", "derived", "predicted")
FILLER = set(
    "a all am and checked check checks complete concluded confident correct done fine good i "
    "is it no ok okay pass passed sure the this verified works x y z yes "
    "да все всё верно нормально ок проверено я уверен уверена".split()
)


def read(path):
    return path.read_text(encoding="utf-8-sig")


def routes(skill):
    entries = ENTRY.findall(read(skill / "SKILL.md"))
    if tuple(key for key, _ in entries) != KEYS:
        raise ValueError("The route table in SKILL.md must contain all eight keys in order.")
    references = (skill / "references").resolve()
    resolved = {}
    seen = set()

    for key, target in entries:
        path = (references / target).resolve()
        folder = path.parent
        chain = []
        while True:
            try:
                card = path.relative_to(references).as_posix()
            except ValueError:
                raise ValueError(f"{key} links outside references: {path.name}.") from None
            if path.parent != folder or path.suffix != ".md":
                raise ValueError(f"{key} must link to Markdown cards in its own folder.")
            if card in seen:
                raise ValueError(f"Card repeated in the declared routes: {card}.")
            seen.add(card)
            chain.append(card)
            following = NEXT.findall(read(path))
            if len(following) > 1:
                raise ValueError(f"{card} links to more than one next card.")
            if not following:
                break
            path = (path.parent / following[0]).resolve()
        if len(chain) != CARD_COUNTS[key]:
            raise ValueError(f"{key}: expected {CARD_COUNTS[key]} linked cards, found {len(chain)}.")
        resolved[key] = chain
    if tuple(resolved["repository"]) != REPOSITORY_CHAIN:
        raise ValueError("The repository route has a fixed order.")
    if resolved["decision"][0] != DECISION_START:
        raise ValueError(f"Decision must start with {DECISION_START}.")
    if resolved["final"] != [FINAL]:
        raise ValueError(f"The final route must contain only {FINAL}.")
    return resolved


def log_blocks(text):
    preface, *blocks = SECTION.split(text)
    if preface.strip() not in ("# Striker review log", "# Island review log"):
        raise ValueError("The journal needs the '# Striker review log' heading.")
    for name, body in zip(blocks[::2], blocks[1::2]):
        fields = {}
        for line in body.splitlines():
            if not line.strip():
                continue
            key, separator, value = line.partition(":")
            if not separator or key.strip() in fields or not value.strip():
                raise ValueError(f"{name.strip()}: invalid or duplicate field {key.strip()!r}.")
            fields[key.strip()] = value.strip()
        yield name.strip(), fields


def field(fields, key):
    value = fields.get(key, "")
    if not value:
        raise ValueError(f"Missing {key}.")
    return value


def direction_list(value):
    keys = [part.strip() for part in value.split(",")]
    if keys != [key for key in FULL if key in keys]:
        raise ValueError("Full directions must be distinct and in table order.")
    return keys


def receipt(fields, final):
    status = field(fields, "Status")
    basis = field(fields, "Basis")
    if status not in STATUSES or (final and status == "not-applicable"):
        raise ValueError(f"Invalid status: {status}.")
    if basis not in BASES:
        raise ValueError(f"Invalid basis: {basis}.")
    target = field(fields, "Target")
    origin, _, excerpt = target.partition(":")
    if origin not in ("answer", "request") or not excerpt.strip():
        raise ValueError("Target needs an exact excerpt prefixed with 'answer:' or 'request:'.")
    for key in ("Check", "Result"):
        words = re.findall(r"[^\W_]+", field(fields, key).casefold())
        if len(words) < 2 or set(words) <= FILLER:
            raise ValueError(f"{key} needs a concrete entry.")
    if status == "corrected":
        before, after = field(fields, "Before"), field(fields, "After")
        if before == after or (basis != "observed" and before.split() == after.split()):
            raise ValueError("A correction needs a real change in the quoted text.")
        return after
    if status == "unresolved":
        return field(fields, "Qualifier")
    return excerpt.strip() if origin == "answer" else None


def update_conditions(fields, conditions, revision=False):
    for key, value in fields.items():
        if not key.startswith("Condition "):
            continue
        item = key[len("Condition "):]
        if revision or not CONDITION_ID.fullmatch(item) or item in conditions:
            raise ValueError(f"Invalid or duplicate condition declaration: {item}.")
        conditions[item] = ("pending", value)

    for item, value in fields.items():
        if not CONDITION_ID.fullmatch(item):
            continue
        if item not in conditions:
            raise ValueError(f"Condition {item} has not been declared.")
        # A spaced typographic dash is an unambiguous substitute for the
        # journal separator. Split once: evidence may itself contain pipes.
        parts = re.split(r"\||\s+[–—]\s+", value, maxsplit=1)
        status = parts[0].strip()
        detail = parts[1].strip() if len(parts) == 2 else ""
        if status not in CONDITION_STATES or not detail or (revision and status != "recheck"):
            raise ValueError(f"{item} needs a valid condition status and concrete detail.")
        if status == "supported":
            words = re.findall(r"[^\W_]+", detail.casefold())
            if len(words) < 2 or set(words) <= FILLER:
                raise ValueError(f"{item} needs concrete supporting evidence.")
        conditions[item] = (status, detail)


def check_log(text, answer, declared, *, next_card=False):
    blocks = iter(log_blocks(text))
    heading, settings = next(blocks, ("", {}))
    if heading != "Route":
        raise ValueError("Start the journal with one Route block.")
    field(settings, "Reason")
    protocol = settings.get("Protocol", "1")
    if protocol not in ("1", "2", "3", "4"):
        raise ValueError(f"Unsupported journal protocol: {protocol}.")
    track_conditions = protocol != "1"
    if not track_conditions:
        # Older logs have the same route except for the new framing card.
        declared = {key: [card for card in cards if card != CONDITIONS_CARD] for key, cards in declared.items()}
    mode = field(settings, "Mode")
    directions = field(settings, "Directions")
    if protocol == "4" and mode != "repository":
        raise ValueError("Protocol 4 is reserved for the repository route.")
    if mode == "repository":
        if protocol != "4" or directions != "repository":
            raise ValueError("Repository requires Protocol: 4 and Directions: repository.")
        selected = ["repository"]
    elif mode == "decision":
        if protocol != "3" or directions != "decision":
            raise ValueError("Decision requires Protocol: 3 and Directions: decision.")
        selected = ["decision"]
    elif mode == "compact" and directions == "compact":
        selected = ["compact"]
    elif mode == "full":
        selected = direction_list(directions)
        if selected[0] != "framing":
            raise ValueError("Full review starts with framing.")
    else:
        raise ValueError("Select repository, decision, full or compact and its valid directions.")

    queued = [card for key in selected for card in declared[key]]
    conditions = {}
    completed = 0
    last_final = None
    latest_excerpt = None
    reviewed_once = False
    for heading, fields in blocks:
        try:
            if heading == "Route update":
                if mode == "repository":
                    raise ValueError("The repository route has a fixed order; no extra directions.")
                field(fields, "Reason")
                additions = direction_list(field(fields, "Add"))
                if any(key in selected for key in additions):
                    raise ValueError("Only previously unselected directions can be added.")
                selected.extend(additions)
                queued.extend(card for key in additions for card in declared[key])
                last_final = latest_excerpt = None
            elif heading == "Revision":
                field(fields, "Reason")
                if not reviewed_once:
                    raise ValueError("A Revision block follows an earlier final review.")
                if track_conditions:
                    update_conditions(fields, conditions, revision=True)
                last_final = latest_excerpt = None
            elif heading == FINAL:
                if completed != len(queued):
                    raise ValueError(f"Complete {queued[completed]} before opening final review.")
                if last_final is not None:
                    raise ValueError("Record a revision or a new direction before repeating final review.")
                last_final = (receipt(fields, final=True),)
                if track_conditions:
                    update_conditions(fields, conditions)
                    pending = [item for item, (status, _) in conditions.items() if status in ("pending", "recheck")]
                    if pending:
                        raise ValueError(f"Conditions still need a current finding: {', '.join(pending)}.")
                if mode == "repository":
                    # Earlier findings can describe a superseded design. Reclose
                    # each condition explicitly against the current answer.
                    stale = [item for item in conditions if item not in fields]
                    if stale:
                        raise ValueError(f"Refresh every condition at final review: {', '.join(stale)}.")
                    if last_final[0] is None:
                        raise ValueError("Final repository review needs a current answer excerpt.")
                reviewed_once = True
            else:
                if completed == len(queued) or heading != queued[completed]:
                    expected = queued[completed] if completed < len(queued) else FINAL
                    raise ValueError(f"Expected {expected}.")
                latest_excerpt = receipt(fields, final=False)
                if track_conditions:
                    # A route with its own register need not redeclare it after expansion.
                    starts_register = heading in (REPOSITORY_CHAIN[0], DECISION_START) or (
                        heading == CONDITIONS_CARD and mode not in ("decision", "repository")
                    )
                    if starts_register and not any(key.startswith("Condition ") for key in fields):
                        raise ValueError("Declare the decisive conditions in this record.")
                    update_conditions(fields, conditions)
                completed += 1
        except ValueError as error:
            raise ValueError(f"{heading}: {error}") from None
    if last_final is None:
        if not next_card:
            if completed != len(queued):
                raise ValueError(f"Missing record for {queued[completed]}.")
            raise ValueError("Missing final review after the last direction or recorded revision.")
        # Older excerpts may have been replaced by later corrections.
        if latest_excerpt and latest_excerpt not in answer:
            raise ValueError(f"{queued[completed - 1]}: latest excerpt is missing from answer.md.")
    elif last_final[0] is not None and last_final[0] not in answer:
        raise ValueError("The latest final review's excerpt is missing from answer.md.")
    for item, (status, detail) in conditions.items():
        if status == "conditional" and detail not in answer:
            raise ValueError(f"The qualification for {item} is missing from answer.md.")
    if not next_card:
        return completed
    if last_final is not None:
        return None
    return queued[completed] if completed < len(queued) else FINAL


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--routes", action="store_true", help="check the declared card chains")
    source.add_argument("--answer", type=Path, help="check a finished public answer and its review log")
    source.add_argument("--next", dest="next_answer", type=Path,
                        help="validate a partial log and print the next card for this answer")
    parser.add_argument("--log", type=Path, help="path to the log, default review-log.md beside the answer")
    args = parser.parse_args()
    if args.log and args.routes:
        parser.error("--log requires --answer or --next")
    try:
        declared = routes(Path(__file__).resolve().parents[1])
        if args.routes:
            for key, cards in declared.items():
                print(f"{key}: {len(cards)}")
        else:
            path = args.answer or args.next_answer
            answer = read(path)
            if not answer.strip():
                raise ValueError("answer.md is empty.")
            log = read(args.log or path.with_name("review-log.md"))
            if args.next_answer:
                card = check_log(log, answer, declared, next_card=True)
                print(f"references/{card}" if card else "complete")
            else:
                count = check_log(log, answer, declared)
                print(f"Recorded sequence and fields valid: {count} direction cards and final review.")
        return 0
    except (OSError, ValueError) as error:
        parser.exit(2, f"review: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
