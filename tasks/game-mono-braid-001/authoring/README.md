# Authoring notes: `game-mono-braid-001`

This folder contains the answer and is not part of the solver's environment. **The video is computer-rendered, not filmed.**

## What happens in the video

The numbers read **3, 2, 1, 4, 5** from left to right. A cover then slides over them. The hands make 48 moves: 40 crossings and 8 feints, in which two cords are moved and put back. After every move, feints included, the braid is pulled up under the cover by a varying amount. The tails end as **2, 4, 5, 1, 3**.

`plan.json` holds the move list. `python3 plan.py --check` replays it and compares the result with `tests/gt.json`. The list is random, so no regular braid pattern gives the answer. No crossing simply unwinds an earlier one.

## Why the whole video is needed

- **No single frame is enough.** Finished braid goes under the cover. The last frame shows the loose ends, but no crossings.
- **The hands cover each crossing while it is made.** It is open to view only between the hands letting go and the braid moving under the cover.
- **Feints look like crossings** until the hands let go. Counting hand movements gives 48, not 40.
- **Errors carry forward.** One missed or misread crossing changes the cord numbers after it.
- **The cords match.** They have the same color, width and twist.

## Why the answer is recoverable

`recover.py` reads the video and the starting label order, which a person reads from the first second. It never opens `plan.json` or `gt.json`:

```bash
FFMPEG=ffmpeg python3 recover.py ../environment/assets/input.mp4 32145
```

It finds all 40 crossings and gives the exact answer. `recovered.jpg` shows the frame it used for each one, and the upper cord is clear in every tile. By its strict test (whole crossing centre visible, bare table below it, no hand nearby), each crossing is open for 2 to 5 frames at 30 fps, most often 3 or 4.

## Rendering

```bash
FFMPEG=ffmpeg WORKERS=16 python3 render.py OUT_DIR
```

`render.py` needs numpy and OpenCV. It writes `input.mp4` (1920x1080, 30 fps, 45.2 s, H.264, no audio) and `truth.json`, which holds the answer and is not committed. The motion is a hand-written model, not a physics simulation.

## Evidence

| Item | Result |
| :--- | :--- |
| Move list replayed against `gt.json` | matches |
| Answer recovered from the committed video | exact match, 40 of 40 crossings |
| Blind model attempt | **solved** by Claude Sonnet 5.6 (see below) |
| Blind attempt by a person | not done |
| Harbor oracle and nop in Docker | not run locally, left to CI |

## Blind model attempt

One agent running Claude Sonnet 5.6 received only `instruction.md`, `input.mp4`, Python with OpenCV, and ffmpeg. It gave the exact answer after about 11 short scripts and 10 image views. For each move it found the frame where the hands were furthest back, then read one crop just below the cover. Its log shows no access to the answer files. It ran on the authoring machine, not in an airgapped container.

## Known limits

- One well-chosen frame per move is enough to read each crossing.

- A rendered scene is cleaner than a filmed one: even light, identical cords and no slack.
- Because the cover edge is fixed, a solver that writes code can check the same strip in every frame, as `recover.py` does.
