# Proposal: `game-mono-braid-001`

**Track five identical cords through a braid**

| Field | Value |
| :--- | :--- |
| Domain | D08 Games & Magic (`game`) |
| Capability | II. Hyper-Capacity |
| Modality | Silent video |
| Source | Original capture, CC-BY-4.0, zero-face |
| Status | **Not validated.** Difficulty is the main open question. |

## Task

Five cords of the same color are braided by hand. The video first shows a number at the top end of each cord, then covers the numbers. After the braiding, the solver reports which number belongs to each cord tail.

## Why it should be solvable

Each crossing swaps the positions of known cords. If every crossing is visible, the final matching has exactly one correct answer.

## Why it is hard

The cords look the same, so appearance cannot recover a lost identity. The solver must follow all five through every crossing, and one missed crossing can break the result.

## Main question: is it too easy?

Asking only for the final matching may be too easy. It has 120 possible answers, so a random guess is right about 0.8% of the time.

A harder version would also ask **which cord went over at each crossing**. This cannot be worked out from the final matching, so it tests whether the solver followed the braiding itself.

The proposed plan is to pilot both versions on the same footage and keep the harder one if the simple version is solved easily. Reviewer opinions on this choice are welcome.

## Capture requirements

1. Every crossing is visible, including which cord is on top.
2. Only two cords cross at a time.
3. The crossing order is random. A regular braid pattern would let a solver calculate the answer from the number of crossings.
4. The cords have no visible differences such as stains, frayed ends or different lengths.
5. The numbers stay covered after the opening shot.

## Draft prompt and answer

Simple version, with tails listed from left to right in the last frame:

```json
{ "tails": [0, 0, 0, 0, 0] }
```

Harder version, which adds the number of the upper cord at each crossing, in time order:

```json
{ "tails": [0, 0, 0, 0, 0], "over": [0, 0, 0] }
```

The zeros are placeholders, and `over` would have one entry per crossing.

## Ground truth and scoring

- A written crossing script is generated before filming and checked against the footage.
- The numbers are uncovered after the take to confirm the final matching. That shot is not given to the solver.
- Reward is 1 only if every requested entry is correct.

## Next steps

1. Film a short pilot and confirm that every crossing can be read.
2. Test both versions and choose one.
3. Record the final take and add the full Harbor task.
