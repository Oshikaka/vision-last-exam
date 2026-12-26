#!/usr/bin/env python3
"""Move list for game-mono-braid-001.

    python3 plan.py --draw    draw a new random move list and write plan.json
    python3 plan.py --check   replay the committed plan and compare with gt.json

A move is [gap, over, done]. Gap 1 is between the two leftmost cords. "L" means the
cord coming from the left passes on top; "R" means the cord from the right does.
done is false for a feint: the two cords are put back and no crossing is made.
"""
import json
import random
import secrets
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORDS, CROSSINGS, FEINTS = 5, 40, 8


def replay(start, moves):
    order, over = list(start), []
    for gap, side, done in moves:
        if done:
            left, right = order[gap - 1], order[gap]
            over.append(left if side == "L" else right)
            order[gap - 1], order[gap] = right, left
    return order, over


def undoes(moves, gap, side):
    """True if this crossing would simply unwind an earlier one."""
    for g, s, done in reversed(moves):
        if done and g == gap:
            return s != side
        if done and abs(g - gap) == 1:
            return False
    return False


def draw(rng):
    start = rng.sample(range(1, CORDS + 1), CORDS)
    n = CROSSINGS + FEINTS
    feints = set(rng.sample(range(2, n - 1), FEINTS))
    moves = []
    while len(moves) < n:
        gap, side, done = rng.randint(1, CORDS - 1), rng.choice("LR"), len(moves) not in feints
        if not done or not undoes(moves, gap, side):
            moves.append([gap, side, done])
    return start, moves


def acceptable(start, moves):
    tails, over = replay(start, moves)
    gaps = [g for g, _, done in moves if done]
    return (all(a != b for a, b in zip(start, tails)) and min(map(over.count, start)) >= 5
            and min(gaps.count(g) for g in range(1, CORDS)) >= 7 and len(over) == CROSSINGS)


def main():
    if sys.argv[1:] == ["--draw"]:
        seed = secrets.randbits(64)
        rng = random.Random(seed)
        while not acceptable(*(p := draw(rng))):
            pass
        tails, over = replay(*p)
        plan = {"seed": seed, "start": p[0], "moves": p[1], "tails": tails, "over": over}
        (HERE / "plan.json").write_text(json.dumps(plan) + "\n")
    elif sys.argv[1:] != ["--check"]:
        sys.exit(__doc__)
    plan = json.loads((HERE / "plan.json").read_text())
    assert acceptable(plan["start"], plan["moves"])
    assert replay(plan["start"], plan["moves"]) == (plan["tails"], plan["over"])
    if sys.argv[1] == "--check":
        gt = json.loads((HERE.parent / "tests" / "gt.json").read_text())
        assert (gt["tails"], gt["over"]) == (plan["tails"], plan["over"]), "gt.json does not match the plan"
    print(f"OK: replaying {len(plan['moves'])} moves gives {len(plan['over'])} crossings and the recorded answer")


main()
