The silent, computer-rendered video `/workspace/input.mp4` shows a braid made of five cords of the same color. The braid is pulled upward behind a board, and only a narrow slot in the board shows it. Work out how the cords cross along the whole braid.

- Input video: `/workspace/input.mp4`
- Output file: `/workspace/answer.json`

The printed numbers above the slot are the numbers of the cords below them in the first frame. The numbers stay on the board and do not move with the cords.

The braid moves mostly upward, but it sometimes slips back down and is then pulled up again. A crossing can therefore pass the slot more than once. Count every crossing on the braid exactly once.

A crossing is a place on the braid where two neighboring cords exchange places. Report two things:

1. `tails`: the number of each cord in the last frame, from left to right as seen in the video.
2. `over`: for every crossing, the number of the cord that passes on top, on the side facing the camera. List the crossings in order along the braid, starting from the part that is in the slot in the first frame. If two crossings are side by side at the same height, list the left one first.

Write a JSON object to `/workspace/answer.json` with the following exact schema:

```json
{
  "tails": [n1, n2, n3, n4, n5],
  "over": [n1, n2, ...]
}
```

All values are integers from 1 to 5. `tails` contains each number exactly once. `over` has one entry per crossing. Both lists must be completely correct.
