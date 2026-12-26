#!/usr/bin/env python3
"""Braid plan for game-mono-braid-001.

    python3 plan.py --draw    draw a new random braid and write plan.json
    python3 plan.py --check   replay the committed plan and compare with gt.json

The braid is a list of rows from top to bottom. A row holds one crossing, or two
crossings side by side (left one first). A crossing is [gap, over]. Gap 1 is between
the two leftmost cords. "L" means the cord coming from the left passes on top; "R"
means the cord from the right does.
"""
import json
import random
import secrets
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORDS, SINGLES, PAIRS = 5, 32, 12


def replay(start, rows):
    order, over = list(start), []
    for gap, side in (c for row in rows for c in row):
        left, right = order[gap - 1], order[gap]
        over.append(left if side == "L" else right)
        order[gap - 1], order[gap] = right, left
    return order, over


def undoes(rows, gap, side):
    """True if this crossing would simply unwind an earlier one."""
    for g, s in reversed([c for row in rows for c in row]):
        if g == gap:
            return s != side
        if abs(g - gap) == 1:
            return False
    return False


def draw(rng):
    start = rng.sample(range(1, CORDS + 1), CORDS)
    kinds = [1] * SINGLES + [2] * PAIRS
    rng.shuffle(kinds)
    rows = []
    for kind in kinds:
        while True:
            gaps = [rng.randint(1, CORDS - 1)] if kind == 1 else list(rng.choice([(1, 3), (1, 4), (2, 4)]))
            row = [[g, rng.choice("LR")] for g in gaps]
            if not any(undoes(rows, g, s) for g, s in row):
                rows.append(row)
                break
    return start, rows


def acceptable(start, rows):
    tails, over = replay(start, rows)
    flat = [c for row in rows for c in row]
    return (all(a != b for a, b in zip(start, tails)) and min(map(over.count, start)) >= 7
            and min(sum(g == k for g, _ in flat) for k in range(1, CORDS)) >= 9
            and abs(sum(1 if s == "L" else -1 for _, s in flat)) <= 8)


def main():
    if sys.argv[1:] == ["--draw"]:
        seed = secrets.randbits(64)
        rng = random.Random(seed)
        while not acceptable(*(p := draw(rng))):
            pass
        tails, over = replay(*p)
        plan = {"seed": seed, "start": p[0], "rows": p[1], "tails": tails, "over": over}
        (HERE / "plan.json").write_text(json.dumps(plan) + "\n")
    elif sys.argv[1:] != ["--check"]:
        sys.exit(__doc__)
    plan = json.loads((HERE / "plan.json").read_text())
    assert acceptable(plan["start"], plan["rows"])
    assert replay(plan["start"], plan["rows"]) == (plan["tails"], plan["over"])
    if sys.argv[1] == "--check":
        gt = json.loads((HERE.parent / "tests" / "gt.json").read_text())
        assert (gt["tails"], gt["over"]) == (plan["tails"], plan["over"]), "gt.json does not match the plan"
    print(f"OK: replaying {len(plan['rows'])} rows gives {len(plan['over'])} crossings and the recorded answer")


main()
