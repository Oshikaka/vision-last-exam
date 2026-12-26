#!/usr/bin/env python3
"""Recover the answer from input.mp4 alone.

    python3 recover.py VIDEO START [--sheet PNG]

START is the printed number order read by eye from the video, for example 12345.
The script never opens plan.json, truth.json or gt.json.

1. Undo the camera drift, using the board on both sides of the slot.
2. Measure how far the braid moved between frames, forward or back, from the part
   of the slot that both frames share.
3. Put every frame's strip at its place along the braid. Slips land on top of
   what was already seen, so nothing is counted twice.
4. Read the crossings from the rebuilt braid.
"""
import os
import subprocess
import sys

import cv2
import numpy as np

W, H = 1920, 1080
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
UP, REACH = 4, 13                        # quarter-pixel steps, largest move per frame


def frames(path):
    p = subprocess.Popen([FFMPEG, "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    while len(buf := p.stdout.read(W * H * 3)) == W * H * 3:
        yield np.frombuffer(buf, np.uint8).reshape(H, W, 3)


def find_slot(img):
    """Corners of the dark slot in the first frame."""
    dark = (img.astype(int).sum(2) < 260) | (img[..., 0].astype(int) > img[..., 2].astype(int) + 8)
    n, lab, stat, _ = cv2.connectedComponentsWithStats(dark.astype(np.uint8))
    k = 1 + int(np.argmax(stat[1:, cv2.CC_STAT_WIDTH]))
    x, y, w, h = stat[k, :4]
    mid = lambda c: float(np.flatnonzero(lab[:, c] == k).mean())
    return x, w, mid(x + 30), mid(x + w - 30), int((lab[:, x + w // 2] == k).sum())


def strips(path):
    """The slot from every frame, with the camera drift removed."""
    out, ref = [], None
    for img in frames(path):
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        if ref is None:
            x, w, yl, yr, h = find_slot(img)
            boxes = [(max(x - 380, 0), int(yl) - 130), (x + w + 60, int(yr) - 130)]
            win = cv2.createHanningWindow((256, 256), cv2.CV_32F)
            ref = [gray[b:b + 256, a:a + 256].astype(np.float32) for a, b in boxes]
        moved = []
        for (a, b), r in zip(boxes, ref):
            d, _ = cv2.phaseCorrelate(r, gray[b:b + 256, a:a + 256].astype(np.float32), win)
            moved.append((a + 128 + d[0], b + 128 + d[1]))
        base = [(a + 128, b + 128) for a, b in boxes]
        z = complex(*np.subtract(*moved[::-1])) / complex(*np.subtract(*base[::-1]))
        # strip coordinates (u along the slot, v across it) -> first frame -> this frame
        slope = (yr - yl) / (w - 60)
        first = np.array([[1, -slope, x], [slope, 1, yl - 30 * slope - h / 2]])
        rot = np.array([[z.real, -z.imag], [z.imag, z.real]])
        M = np.c_[rot @ first[:, :2], rot @ (first[:, 2] - base[0]) + moved[0]]
        out.append(cv2.warpAffine(img, M, (int(w), h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP))
    return np.array(out)


def flatten(S):
    """Drop the slot's rim and undo the fixed shade that its upper edge casts.

    Over the whole video every row of the slot sees the same braid, so all rows
    should have the same average and spread.
    """
    S = S[:, 3:-2, 12:-12].astype(np.float32)
    mean, std = S.mean((0, 2)), S.std((0, 2))
    mid = len(mean) // 2
    return ((S - mean[None, :, None]) * (std[mid] / std)[None, :, None] + mean[mid]).clip(0, 255)


def motion(S):
    """Movement between neighboring frames in pixels, positive when the braid goes up."""
    # compression repeats faint noise from frame to frame, which looks like "no movement": blur it away
    small = np.array([cv2.GaussianBlur(f, (0, 0), 5, sigmaY=1.3) for f in S.mean(3)])[:, :, :S.shape[2] // 4 * 4]
    small = small.reshape(*small.shape[:2], -1, 4).mean(3)
    n, h, w = small.shape
    grid = np.meshgrid(np.arange(w, dtype=np.float32), np.arange((h - 1) * UP + 1, dtype=np.float32) / UP)
    fine = np.array([cv2.remap(f, *grid, cv2.INTER_CUBIC) for f in small])
    steps = np.arange(-REACH * UP, REACH * UP + 1)
    cost = np.empty((n - 1, len(steps)), np.float32)
    L = fine.shape[1]
    for j, d in enumerate(steps):                      # row r of the later frame was row r + d before
        a, b = (fine[:-1, d:], fine[1:, :L - d]) if d >= 0 else (fine[:-1, :L + d], fine[1:, -d:])
        cost[:, j] = ((a - b) ** 2).mean((1, 2))
    cost = 40 * np.log(cost + .3)                      # a relative scale: straight stretches have little contrast
    # smooth path: the speed cannot jump between frames
    jump = .02 * (steps[:, None] - steps[None]) ** 2 / UP
    jump = np.minimum(jump, 30)
    total, back = cost[0].copy(), []
    for c in cost[1:]:
        t = total[None] + jump
        k = t.argmin(1)
        back.append(k)
        total = t[np.arange(len(steps)), k] + c
    path = [int(total.argmin())]
    for k in back[::-1]:
        path.append(int(k[path[-1]]))
    return steps[path[::-1]] / UP


def rebuild(S, move):
    pos = np.r_[0, np.cumsum(move)]
    pos -= pos.min()
    n, h, w = S.shape[:3]
    acc, wt = np.zeros((int(pos.max()) + h + 3, w, 3)), np.zeros(int(pos.max()) + h + 3)
    soft = np.minimum(np.arange(h), np.arange(h)[::-1]).astype(float)
    for f, p in zip(S, pos):
        i, r = int(p), p - int(p)
        for k, a in ((0, 1 - r), (1, r)):
            acc[i + k:i + k + h] += f * (soft * a)[:, None, None]
            wt[i + k:i + k + h] += soft * a
    return (acc / np.maximum(wt, 1e-6)[:, None, None]).clip(0, 255).astype(np.uint8), pos


def runs(line):
    d = np.flatnonzero(np.diff(np.r_[0, line.astype(np.int8), 0]))
    return list(zip(d[::2], d[1::2]))


def read(whole):
    """Crossings from top to bottom: (row, gap, True if the cord from the left is on top)."""
    cord = whole[..., 0].astype(int) - whole[..., 2] > 5
    ends = [r for r in runs(cord[8:28].mean(0) > .5) if r[1] - r[0] > 40]
    lanes = [(a + b) / 2 for a, b in ends]
    assert len(lanes) == 5, lanes
    g = cv2.GaussianBlur(cv2.cvtColor(whole, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 5)
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
    found = []
    for gap in range(4):
        x = int((lanes[gap] + lanes[gap + 1]) / 2)
        for a, b in runs(cv2.medianBlur((cord[:, x - 5:x + 6].mean(1) > .5).astype(np.uint8)[:, None], 9)[:, 0]):
            if b - a < 30:
                continue
            y = (a + b) // 2
            box = np.s_[max(y - 24, 0):y + 25, x - 26:x + 27]
            d = float((gx[box] * gy[box]).sum() / (gx[box] ** 2 + gy[box] ** 2).sum())
            found.append((y, gap, d, b - a))
    found.sort()
    rows = []
    for f in found:                                    # side by side: left one first
        if rows and f[0] - rows[-1][0][0] < 45:
            rows[-1].append(f)
        else:
            rows.append([f])
    return [f for r in rows for f in sorted(r, key=lambda f: f[1])], [len(r) for r in rows]


def main():
    path, start = sys.argv[1], [int(v) for v in sys.argv[2]]
    S = flatten(strips(path))
    move = motion(S)
    whole, pos = rebuild(S, move)
    if "--sheet" in sys.argv:
        k = 6
        h = -(-len(whole) // k)
        cols = [np.pad(whole[i * h:(i + 1) * h], ((0, h - len(whole[i * h:(i + 1) * h])), (12, 12), (0, 0))) for i in range(k)]
        cv2.imwrite(sys.argv[sys.argv.index("--sheet") + 1], cv2.resize(np.hstack(cols), None, fx=.35, fy=.35, interpolation=cv2.INTER_AREA))
    if "--track" in sys.argv:
        np.save(sys.argv[sys.argv.index("--track") + 1], pos)
    back = [(a, b) for a, b in runs(move < -.6) if b - a > 5]
    print(f"slot {S.shape[2]}x{S.shape[1]} px, {len(S)} frames, braid length {len(whole)} px, {len(back)} slips back")
    crossings, per_row = read(whole)
    # The cords' twist slants every reading by the same amount, so the two kinds of
    # crossing are split at the widest gap between readings, not at zero.
    tilt = np.sort([c[2] for c in crossings])
    j = int(np.argmax(np.diff(tilt)))
    cut = (tilt[j] + tilt[j + 1]) / 2
    order, over = list(start), []
    for y, g, d, size in crossings:
        over.append(order[g] if d < cut else order[g + 1])
        order[g], order[g + 1] = order[g + 1], order[g]
        print(f"at {y:5d}  gap {g + 1}  {'left ' if d < cut else 'right'} cord on top  ({d:+.2f}, {size} px)")
    print("crossings:", len(crossings), "in", len(per_row), f"rows | direction readings: {tilt[0]:.2f} to {tilt[j]:.2f} and {tilt[j + 1]:.2f} to {tilt[-1]:.2f}")
    print('{"tails": %s, "over": %s}' % (order, over))


main()
