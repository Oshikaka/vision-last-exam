# Authoring notes: `game-mono-braid-001`

This folder contains the answer and is not part of the solver's environment. **The video is computer-rendered, not filmed.**

## What happens in the video

A finished braid of five identical cords is pulled up behind a board. A slot 20 pixels high shows it. One crossing takes 156 pixels of braid, so no frame shows a whole crossing. The numbers on the board read **2, 4, 1, 5, 3** and give the cord order in the first frame.

The braid has 56 crossings in 44 rows. Twelve rows hold two crossings side by side. The braid slips back down 12 times, and 16 rows pass the slot three times. The cords end as **5, 3, 2, 4, 1**.

`plan.json` holds the crossings. `python3 plan.py --check` replays them and compares the result with `tests/gt.json`. The braid is random, and no crossing simply unwinds an earlier one.

## Why the whole video is needed

- **No frame is enough.** The braid has to be rebuilt from thin strips seen at different times.
- **The speed changes.** Equal time steps are not equal lengths of braid.
- **Slips repeat crossings.** Stacking strips in time order shows some crossings three times, and the middle one is upside down. The direction of movement has to be measured.
- **Errors carry forward.** One missed or misread crossing changes the cord numbers after it.
- **The cords match.** They have the same color, width and twist.

## Why the answer is recoverable

`recover.py` reads the video and the printed numbers, which a person reads by eye. It never opens `plan.json` or `gt.json`:

```bash
FFMPEG=ffmpeg python3 recover.py ../environment/assets/input.mp4 24153 --sheet braid.png
```

It removes the camera drift, measures the movement between neighboring frames from the part of the slot they share, and puts every strip at its place on the braid. It then finds all 56 crossings and gives the exact answer. `recovered.jpg` is the braid it rebuilt, in six columns from left to right. The upper cord is clear at every crossing.

The braid never moves more than 9.5 pixels between frames, so neighboring frames always share about half of the slot.

## Rendering

```bash
FFMPEG=ffmpeg WORKERS=16 python3 render.py OUT_DIR
```

`render.py` needs numpy and OpenCV. It writes `input.mp4` (1920x1080, 30 fps, 95.3 s, H.264, no audio), plus `truth.json` and `braid.png`, which hold the answer and are not committed. The motion is a hand-written model, not a physics simulation.

## Evidence

| Item | Result |
| :--- | :--- |
| Braid replayed against `gt.json` | matches |
| Answer recovered from the committed video | exact match, 56 of 56 crossings |
| Blind model attempts | **solved** by both models tried (see below) |
| Blind attempt by a person | not done |
| Harbor oracle and nop in Docker | not run locally, left to CI |

## Earlier version

An earlier render showed two hands making 40 crossings above a cover. Claude Sonnet 5.6 solved it blind, because one good frame per move was enough. This version removes that shortcut.

## Blind model attempts

Two agents each received only `instruction.md`, `input.mp4`, Python with OpenCV, and ffmpeg. They ran on the authoring machine, not in an airgapped container. Their logs show no access to the answer files.

| Model | Result | Effort |
| :--- | :--- | :--- |
| Claude Opus 5.6 | **exact answer** | about 6 scripts, 9 image views |
| Claude Sonnet 5.6 | **exact answer** | about 28 script runs, 15 image views |

Both measured the movement between frames, stitched the strips into one picture of the braid and read that picture. The slot view stops a solver that only looks at frames, but not one that writes code. There is no evidence yet of a frontier model failing this task.
