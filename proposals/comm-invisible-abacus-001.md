# Proposal: `comm-invisible-abacus-001`

**Read an abacus that has been removed from the video**

| Field | Value |
| :--- | :--- |
| Domain | D11 Human Communication (`comm`) |
| Capability | III. Super-Decoding |
| Modality | Silent video |
| Source | Original capture, CC-BY-4.0, zero-face |
| Status | **Not validated.** A pilot recording is needed first. |

## Task

The solver is given the starting number on an abacus. The video then shows a hand making a series of bead moves, but the abacus itself is invisible. Only the hand and four corner markers remain. The solver reports the final number.

## How the video is made

The abacus is painted green and removed by chroma keying. The four corner markers stay visible, so the solver can work out where each rod and bead position would be.

## Why it should be solvable

The starting number is known, so each move updates a known state. The markers fix the abacus position. Fingertip position should then show which rod was touched, and fingertip height should show how many beads moved.

This is still a hypothesis. It depends on the pilot described below.

## Why it is hard

- The solver must infer both the rod and the number of beads from fingertip position alone.
- One misread move can make the final number wrong.
- The solver has to keep the full abacus state across the whole sequence.

Related tasks are far from solved: on the VLE leaderboard, the top model, GPT-6.3 Astra, passes 3 of 18 tasks in the Language & HCI domain (checked 2026-12-26).

## Pilot: the go/no-go test

**Can a one-bead move be told apart from a two-bead move after keying?**

1. Film labelled one-bead and two-bead moves on several rods, in random order.
2. Key out the abacus.
3. Have someone who did not see the original footage label each move from the keyed video.

If the two cannot be separated reliably, the camera angle or abacus size has to change, or the task should be dropped.

## Draft prompt and answer

The prompt would give the starting number, the abacus type, the number of rods, the value of each bead, the position of the units rod, and the location of the markers relative to the frame.

```json
{ "final_value": "<digits>" }
```

## Ground truth and scoring

- The original footage, before keying, shows the true bead positions after every move.
- Reward is 1 only if the final number matches exactly.
- The original footage stays out of the solver's environment.

## Open risks

- **Keying leaks.** Green edges, shadows or reflections could reveal the beads. The keyed video needs a frame-by-frame check.
- **Damaged hand edges.** Green light on the fingers could cause keying to erase fingertips, which carry the signal.
- **Accidental touches.** A finger may brush a bead without moving it. The performer should move deliberately, and unclear takes should be discarded.
