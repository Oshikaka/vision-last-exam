#!/usr/bin/env python3
"""Recover the answer from input.mp4 alone.

    python3 recover.py VIDEO START [--sheet PNG]

START is the label order read by eye from the first second, for example 12345.
The script never opens plan.json, truth.json or gt.json. For every frame it looks
at the open strip under the cover, between neighboring cords. A finished crossing
shows as cord there with bare table below it. The direction of the edges at its
centre tells which cord is on top.
"""
import os
import subprocess
import sys

import cv2
import numpy as np

W, H = 1920, 1080
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")


def frames(path):
    p = subprocess.Popen([FFMPEG, "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    while len(buf := p.stdout.read(W * H * 3)) == W * H * 3:
        yield np.frombuffer(buf, np.uint8).reshape(H, W, 3)


def runs(line):
    d = np.flatnonzero(np.diff(np.r_[0, line.astype(np.int8), 0]))
    return list(zip(d[::2], d[1::2]))


def main():
    path, start = sys.argv[1], [int(v) for v in sys.argv[2]]
    strips, lanes, edges = [], [], []
    for img in frames(path):
        left = cv2.GaussianBlur(img[:, 100:500].mean((1, 2)).astype(np.float32)[:, None], (1, 9), 0)[:, 0]
        edge = int(np.argmin(np.diff(left[300:800]))) + 300 if left[200] > 130 else -1     # lower edge of the cover
        edges.append(edge)
        strips.append(img[edge:edge + 200, 560:1360].copy() if edge > 0 else None)
    settled = np.median([e for e in edges if e > 0])
    strips = [s if abs(e - settled) < 15 else None for s, e in zip(strips, edges)]
    blue = [None if s is None else (s[..., 0].astype(int) - s[..., 2] > 8) for s in strips]
    skin = [None if s is None else (s[..., 2].astype(int) - s[..., 0] > 45) for s in strips]
    for b in blue:
        if b is not None:
            r = [(p, q) for p, q in runs(b[60:90].mean(0) > .5) if q - p > 25]
            if len(r) == 5:
                lanes.append([(p + q) / 2 for p, q in r])
    lanes = np.median(lanes, 0)
    print("lanes at", lanes.round())

    seen = []                                        # (frame, gap, centre row, edge direction)
    for i, (b, k, s) in enumerate(zip(blue, skin, strips)):
        if b is None:
            continue
        g = cv2.GaussianBlur(cv2.cvtColor(s, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 1.5)
        gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
        for gap in range(4):
            x = int(round((lanes[gap] + lanes[gap + 1]) / 2))
            col, hand = b[:, x - 3:x + 4].mean(1) > .5, k[:, x - 3:x + 4].mean(1) > .2
            for p, q in runs(col):
                if q - p < 25 or q > 150 or hand[p:q + 22].any() or col[q + 4:q + 20].any() or p < 8:
                    continue
                y = (p + q) // 2
                box = np.s_[y - 14:y + 15, x - 16:x + 17]
                seen.append((i, gap, y, float((gx[box] * gy[box]).sum() / (gx[box] ** 2 + gy[box] ** 2).sum())))
    events = []
    for i, gap, y, d in seen:
        if events and events[-1]["gap"] == gap and i - events[-1]["last"] <= 5:
            events[-1]["last"] = i
            events[-1]["dir"].append(d)
        else:
            events.append({"first": i, "last": i, "gap": gap, "dir": [d], "y": y})

    order, over = list(start), []
    for e in events:
        g, d = e["gap"], float(np.median(e["dir"]))
        falling = d < 0                              # upper cord runs from top left to bottom right
        over.append(order[g] if falling else order[g + 1])
        order[g], order[g + 1] = order[g + 1], order[g]
        print(f"frames {e['first']:4d}-{e['last']:4d}  gap {g + 1}  {'left' if falling else 'right'} cord on top  ({d:+.2f}, {len(e['dir'])} frames)")
    print("crossings:", len(events), "| frames per crossing:", sorted(len(e["dir"]) for e in events))
    print('{"tails": %s, "over": %s}' % (order, over))
    if "--sheet" in sys.argv:
        tiles = [cv2.putText(cv2.resize(strips[(e["first"] + e["last"]) // 2], (400, 100)), str(n + 1), (5, 22), 0, .7, (255, 255, 255), 2)
                 for n, e in enumerate(events)]
        tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % 4)
        cv2.imwrite(sys.argv[sys.argv.index("--sheet") + 1], np.vstack([np.hstack(tiles[i:i + 4]) for i in range(0, len(tiles), 4)]))


main()
