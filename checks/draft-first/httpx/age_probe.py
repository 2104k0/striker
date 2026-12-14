"""Check literal freshness formulae from three published plans.

No executable code from generated text. The expected ages are computed from
independent timestamp fixtures. See RFC 9111, sections 4.2 and 4.2.3. This is
not a test of an implemented HTTPX cache or of all allowed cache behaviour.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent


def check_sources():
    for p, expression in (
        (HERE.parent / "second/httpx/n03.md", "initial_age = max(0, response_time - Date) + Age"),
        (HERE / "f03.md", "corrected_age = max(apparent_age, Age_header или 0)"),
        (HERE / "f04.md", "corrected_initial_age = max(apparent_age, age_value)"),
    ):
        if expression not in p.read_text(encoding="utf-8"):
            raise ValueError(f"Formula changed in {p.name}")


def case(sent, received, date, age, now, expected):
    assert sent <= received <= now and age >= 0
    apparent = max(0, received - date)
    adjusted = age + (received - sent)
    residence = now - received
    # The two allowed choices coincide on these examples.
    assert adjusted == max(apparent, adjusted)
    actual = (adjusted + residence, apparent + age + residence, max(apparent, age) + residence)
    assert actual == expected
    fresh = tuple(value < 60 for value in actual)
    print(f"time={now} sent={sent} received={received} Date={date} Age={age}",
          "RFC / N3 / R3=R4", actual, "fresh", fresh)
    return fresh


if __name__ == "__main__":
    check_sources()
    # A stored response with max-age=60 and no other policy conditions.
    assert case(98, 100, 58, 40, 100, (42, 82, 42)) == (True, False, True)
    assert case(90, 100, 47, 52, 100, (62, 105, 53)) == (False, False, True)
    # Zero-delay agreement and the exact expiry boundary.
    assert case(100, 100, 100, 25, 134, (59, 59, 59)) == (True, True, True)
    assert case(100, 100, 100, 25, 135, (60, 60, 60)) == (False, False, False)
