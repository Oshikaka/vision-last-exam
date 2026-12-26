#!/usr/bin/env python3
"""Deterministic verifier for game-mono-braid-001."""
import argparse
import json
import sys
from pathlib import Path


def unique_keys(pairs):
    out = dict(pairs)
    if len(out) != len(pairs):
        raise ValueError("duplicate JSON key")
    return out


KEYS = {"tails", "over"}


def parse(data):
    tails, over = data["tails"], data["over"]
    for name, value in (("tails", tails), ("over", over)):
        if not isinstance(value, list) or any(type(v) is not int or not 1 <= v <= 5 for v in value):
            raise ValueError(f"'{name}' must be a list of integers from 1 to 5")
    if sorted(tails) != [1, 2, 3, 4, 5]:
        raise ValueError("'tails' must contain each number from 1 to 5 exactly once")
    return {"tails": tails, "over": over}


def compare(answer, truth):
    return {
        "tails_correct": answer["tails"] == truth["tails"],
        "over_correct": answer["over"] == truth["over"],
        "over_length": len(answer["over"]),
    }



def main() -> int:
    parser = argparse.ArgumentParser()
    for name in ("gt", "pred", "reward", "report"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    args = parser.parse_args()

    gt = json.loads(args.gt.read_text(encoding="utf-8"))
    report = {"task": "vle/game-mono-braid-001", "valid_format": False, "passed": False, "error": None}
    try:
        pred = json.loads(args.pred.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
        if not isinstance(pred, dict) or set(pred) != KEYS:
            raise ValueError(f"answer must be a JSON object with exactly these keys: {sorted(KEYS)}")
        answer = parse(pred)
        report["valid_format"] = True
        report.update(compare(answer, parse(gt)))
        report["passed"] = answer == parse(gt)
    except (OSError, ValueError, RecursionError) as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"

    report["reward"] = int(report["passed"])
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    args.reward.write_text(f"{report['reward']}\n", encoding="utf-8")
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
