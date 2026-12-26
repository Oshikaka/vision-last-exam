The silent, computer-rendered video `/workspace/input.mp4` shows two hands braiding five cords of the same color. At the start, a number from 1 to 5 is visible at the fixed top end of each cord. A cover then hides the numbers. After every move, the braid is pulled up under this cover. Follow each cord through the whole braid.

- Input video: `/workspace/input.mp4`
- Output file: `/workspace/answer.json`

In each move, the hands take two neighboring cords. Usually the two cords exchange places, and this counts as one crossing. Sometimes the hands put both cords back where they were, and this does not count as a crossing.

Report two things:

1. `tails`: the number of each cord at the loose bottom ends in the last frame, from left to right as seen in the video.
2. `over`: for every crossing, in time order, the number of the cord that passes on top, on the side facing the camera.

Write a JSON object to `/workspace/answer.json` with the following exact schema:

```json
{
  "tails": [n1, n2, n3, n4, n5],
  "over": [n1, n2, ...]
}
```

All values are integers from 1 to 5. `tails` contains each number exactly once. `over` has one entry per crossing. Both lists must be completely correct.
