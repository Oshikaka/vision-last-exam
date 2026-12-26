# Proposal: `comm-twinknob-sketch-001`

**Read a hidden drawing from two hands turning two knobs**

| Field | Value |
| :--- | :--- |
| Domain | D11 Human Communication (`comm`) |
| Capability | III. Super-Decoding |
| Modality | Silent video |
| Source | Original capture, CC-BY-4.0, zero-face |
| Status | Simulated. No footage recorded yet. |

## Task

A person writes a random character string on a mechanical two-knob drawing toy. The screen is covered. The video shows only the two hands turning the knobs. The solver reports the string.

## Why it is solvable

One knob moves the stylus left and right, and the other moves it up and down. The two rotation angles therefore determine the line.

In the author's simulation, hands covered the knobs about 70% of the time, and the reconstruction error was about 5% of the character height. The simulation code is not included in this PR.

## Why it is hard

- The solver must track two knobs at the same time.
- It must add up rotation frame by frame, so an early mistake shifts everything drawn afterwards.
- The knobs are hidden for much of the video, so the solver has to bridge many short gaps.

## Capture requirements

1. **Each knob carries a clear visual mark.** Without one, rotation cannot be measured.
2. **No single occlusion lasts longer than 0.4 s.** Without this limit, 74 of 100 simulated runs lost count of a full turn.
3. **Turning speed stays low enough for the gaps.** With one mark per knob, rotation during a gap is unambiguous only below half a turn. At 0.4 s, that means under 1.25 turns per second.

Every take is checked against these limits before it is accepted.

## Draft prompt and answer

The prompt would state which knob controls which axis, which rotation direction moves the stylus right and up, and the allowed characters. The stylus cannot lift, so the prompt would also say that joining strokes connect the characters.

```json
{ "text": "<characters in drawing order>" }
```

## Ground truth and scoring

- A random generator chooses the string before filming.
- A photo of the uncovered screen after the take confirms what was drawn.
- Reward is 1 only for an exact match. Edit distance goes to `report.json`.
- Look-alike characters such as `0`/`O` and `1`/`I` are left out of the character set.

## Open risks

- **Knob backlash.** A real toy may have slack when a knob reverses, which the simulation may not capture. The pilot should measure it.
- **Joining strokes.** They could make some characters ambiguous. The font and stroke order need a legibility check on the real screen.

## Next steps

1. Film a short pilot and measure occlusion lengths, turning speed and backlash.
2. Reconstruct the pilot string from the video alone.
3. If that works, record the final take and add the full Harbor task.
