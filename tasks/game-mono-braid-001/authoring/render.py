#!/usr/bin/env python3
"""Render the game-mono-braid-001 video from plan.json.

    python3 render.py OUT_DIR [--still FRAME ...]

Needs numpy, opencv-python-headless and an ffmpeg binary (set FFMPEG to override).
Writes OUT_DIR/input.mp4, OUT_DIR/truth.json and OUT_DIR/braid.png. The last two
hold the answer and must stay out of environment/.
"""
import json
import math
import os
import subprocess
import sys
from multiprocessing import get_context
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
W, H, FPS, SUB = 1920, 1080, 30, 4       # SUB: sub-frames averaged for motion blur
CORD_R, SPACING = 36.0, 150.0            # cord radius and distance between neighbors, pixels
CROSS_H = 156.0                          # length of braid taken by one crossing
SLOT_Y, SLOT_H, SLOT_W = 600, 20, 860    # the open slot: top edge, height, width
TWIST = 46.0                             # length of one turn of the cord's twist
SLIPS = 12                               # times the braid slips back down
CX = W / 2
TILT = cv2.getPerspectiveTransform(
    np.float32([[0, 0], [W, 0], [W, H], [0, H]]),
    np.float32([[-12, -30], [W + 8, -18], [W + 60, H + 40], [-75, H + 45]]))


def smooth(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3 - 2 * u)


# ---------------------------------------------------------------- braid shape
def braid(rng):
    """Centre x, slope and height of every cord for each pixel along the braid."""
    plan = json.loads((HERE / "plan.json").read_text())
    s, at = 230.0, []
    for _ in plan["rows"]:
        at.append(s)
        s += CROSS_H * rng.uniform(1.02, 1.32)
    length = int(s + 260)
    rows = np.arange(length, dtype=np.float32)
    lane, z, order = np.repeat(np.arange(5, dtype=np.float32)[:, None], length, 1), np.zeros((5, length), np.float32), list(range(5))
    for centre, row in zip(at, plan["rows"]):
        step = smooth((rows - centre + CROSS_H / 2) / CROSS_H)
        bump = smooth(1 - np.abs(rows - centre) / (.8 * CROSS_H))
        for gap, side in row:
            a, b = order[gap - 1], order[gap]
            lane[a] += step
            lane[b] -= step
            up, down = (a, b) if side == "L" else (b, a)
            z[up] += .62 * CORD_R * bump
            z[down] -= .62 * CORD_R * bump
            order[gap - 1], order[gap] = b, a
    x = (lane - 2) * SPACING + 4 * np.sin(rows / 270 + np.arange(5)[:, None] * 1.7)
    return plan, at, x.astype(np.float32), np.gradient(x, axis=1).astype(np.float32), z


# ---------------------------------------------------------------- motion
def travel(rng, first, last):
    """Braid position at the slot for every sub-frame: mostly forward, with slips back."""
    turns = np.sort(rng.uniform(first + 500, last - 500, SLIPS))
    while np.diff(turns).min() < 290:
        turns = np.sort(rng.uniform(first + 500, last - 500, SLIPS))
    legs, here = [], first
    for p in turns:
        back = rng.uniform(120, 430)
        legs += [(here, p), (p, p - back)]
        here = p - back
    legs.append((here, last))
    pos, v = [np.full(int(1.2 * FPS * SUB), first)], 0.0
    for a, b in legs:
        sign, p, phase = np.sign(b - a), a, rng.uniform(0, 7)
        out, v, n = [], 0.0, 0
        while (b - p) * sign > .4:
            n += 1
            goal = 5.6 + 2.9 * math.sin(n / (SUB * 13.0) + phase) + 1.0 * math.sin(n / (SUB * 4.1) + 2 * phase)
            goal = min(goal, .28 * abs(b - p) + .5)            # brake before turning round
            v += np.clip(goal - v, -1.3 / SUB, 1.3 / SUB) if goal > v else goal - v
            p += sign * v / SUB
            out.append(p)
        pos += [np.array(out), np.full(int(rng.integers(0, 5)) * SUB, p)]
    pos.append(np.full(int(1.5 * FPS * SUB), pos[-1][-1] if len(pos[-1]) else last))
    pos = np.concatenate(pos)
    return pos[:len(pos) // SUB * SUB].reshape(-1, SUB)


# ---------------------------------------------------------------- drawing
def board(labels):
    rng = np.random.default_rng(9)
    grain = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 55, sigmaY=1.3)
    fine = cv2.GaussianBlur(rng.normal(0, 7, (H, W)).astype(np.float32), (0, 0), 1.3)
    img = (178 + 5 * grain / grain.std() + fine)[..., None] * np.float32([.78, .91, 1])
    img *= np.linspace(1.05, .93, W, dtype=np.float32)[None, :, None]
    ink = np.zeros((H, W), np.uint8)
    for i, n in enumerate(labels):
        x = int(CX + (i - 2) * SPACING)
        cv2.putText(ink, str(n), (x - 34, SLOT_Y - 62), cv2.FONT_HERSHEY_DUPLEX, 3.2, 255, 7, cv2.LINE_AA)
        cv2.line(ink, (x, SLOT_Y - 42), (x, SLOT_Y - 18), 255, 5, cv2.LINE_AA)
    for x, y in ((120, 110), (W - 120, 110), (120, H - 110), (W - 120, H - 110)):
        cv2.circle(img, (x + 3, y + 4), 25, (92, 104, 112), -1, cv2.LINE_AA)
        cv2.circle(img, (x, y), 23, (150, 158, 164), -1, cv2.LINE_AA)
        cv2.line(img, (x - 13, y - 8), (x + 13, y + 8), (84, 90, 96), 5, cv2.LINE_AA)
    return img * (1 - .8 * (ink / np.float32(255)))[..., None]


def slot_mask():
    m = np.zeros((H, W), np.uint8)
    x0, x1, r = int(CX - SLOT_W / 2), int(CX + SLOT_W / 2), 6
    cv2.rectangle(m, (x0 + r, SLOT_Y), (x1 - r, SLOT_Y + SLOT_H - 1), 255, -1)
    cv2.rectangle(m, (x0, SLOT_Y + r), (x1, SLOT_Y + SLOT_H - 1 - r), 255, -1)
    for x in (x0 + r, x1 - r):
        for y in (SLOT_Y + r, SLOT_Y + SLOT_H - 1 - r):
            cv2.circle(m, (x, y), r, 255, -1, cv2.LINE_AA)
    return m / np.float32(255)


def cord_rows(shape, s, sway):
    """Shaded cords for the given positions along the braid, one image row each."""
    _, _, X, D, Z = shape
    xs = np.arange(W, dtype=np.float32) - CX - sway
    n, i0 = len(s), np.clip(np.floor(s).astype(int), 0, X.shape[1] - 2)
    f = np.clip(s - i0, 0, 1).astype(np.float32)
    pick = lambda A, c: A[c, i0] * (1 - f) + A[c, i0 + 1] * f
    best, alpha = np.full((n, W), -1e3, np.float32), np.zeros((n, W), np.float32)
    col = np.zeros((n, W, 3), np.float32)
    for c in range(5):
        x, slope, z = pick(X, c), pick(D, c), pick(Z, c)
        norm = np.sqrt(1 + slope ** 2)
        d = (xs[None] - x[:, None]) / norm[:, None]
        q = np.clip(d / CORD_R, -1, 1)
        inside = np.clip(CORD_R - np.abs(d) + .5, 0, 1)
        nz = np.sqrt(1 - q * q)
        height = z[:, None] + CORD_R * nz
        nx, ny = q / norm[:, None], -q * (slope / norm)[:, None]
        light = np.clip(-.40 * nx - .50 * ny + .77 * nz, 0, 1)
        twist = np.sin(2 * np.pi * (s[:, None] / TWIST + .13 * c) + 2.1 * np.arcsin(q))
        shade = np.float32([150, 128, 92]) * ((.34 + .66 * light) * (1 + .20 * twist))[..., None] + 20 * (light ** 18)[..., None]
        win = (inside > 0) & (height > best)
        col = np.where(win[..., None], col * (1 - inside[..., None]) + shade * inside[..., None], col)
        alpha = np.where(win, np.maximum(alpha, inside), alpha)
        best = np.where(win & (inside > .5), height, best)
    solid = np.where(best > -1e2, best, -CORD_R)
    near = cv2.GaussianBlur(solid, (0, 0), 10)
    col *= np.clip(1 - .012 * np.maximum(near - solid, 0), .55, 1)[..., None]     # contact shade
    sh = cv2.GaussianBlur(cv2.warpAffine(alpha, np.float32([[1, 0, 12], [0, 1, 18]]), (W, n)), (0, 0), 11)
    back = np.float32([58, 64, 70]) * (1 - .5 * sh)[..., None]
    return back * (1 - alpha[..., None]) + col * alpha[..., None]


def camera(t):
    """Perspective tilt plus slight handheld drift."""
    x = 5 * math.sin(1.1 * t) + 3 * math.sin(2.9 * t + 1)
    y = 4 * math.sin(.9 * t + 2) + 3 * math.sin(3.7 * t)
    a = math.radians(.25 * math.sin(.7 * t + .5))
    c, s = math.cos(a), math.sin(a)
    cx, cy = W / 2, H / 2
    return np.array([[c, -s, cx - c * cx + s * cy + x], [s, c, cy - s * cx - c * cy + y], [0, 0, 1]]) @ TILT


CACHE = {}
PAD = 60


def frame(args):
    shape, pos, i = args
    if not CACHE:
        cv2.setNumThreads(1)
        CACHE.update(board=board(shape[0]["start"]), mask=slot_mask())
    y = np.arange(SLOT_Y - PAD, SLOT_Y + SLOT_H + PAD, dtype=np.float32)
    acc = 0
    for k in range(SUB // 2):                                # shutter open for half the frame
        sway = 5 * math.sin((i + k / SUB) / 17) + 2 * math.sin((i + k / SUB) / 5.3)
        acc = acc + cord_rows(shape, y - SLOT_Y - SLOT_H / 2 + pos[i][k], sway)
    img = CACHE["board"].copy()
    band = np.s_[SLOT_Y - PAD:SLOT_Y + SLOT_H + PAD]
    depth = np.clip((y - SLOT_Y) / 3, 0, 1)                  # the board's upper edge shades the cords
    m = CACHE["mask"][band][..., None]
    img[band] = img[band] * (1 - m) + acc / (SUB // 2) * (.75 + .25 * depth)[:, None, None] * m
    img = cv2.warpPerspective(img, camera(i / FPS), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    img += cv2.resize(np.random.default_rng(1000 + i).normal(0, 1.6, (H // 2, W // 2, 3)).astype(np.float32), (W, H))
    return np.clip(img, 0, 255).astype(np.uint8)


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(20261228)
    shape = braid(rng)
    at, length = shape[1], shape[2].shape[1]
    pos = travel(rng, 90.0, length - 90.0)
    n = len(pos)
    whole = cord_rows(shape, np.arange(length, dtype=np.float32), 0)[:, int(CX - SLOT_W / 2):int(CX + SLOT_W / 2)]
    cv2.imwrite(str(out / "braid.png"), cv2.resize(np.clip(whole, 0, 255).astype(np.uint8), None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA))
    (out / "truth.json").write_text(json.dumps({"fps": FPS, "frames": n, "rows_at": at, "position": np.round(pos[:, 0], 2).tolist()}))
    speed = np.abs(np.diff(pos[:, 0]))
    print(f"frames: {n}, fastest {speed.max():.1f} px/frame, mean {speed.mean():.1f}")
    with get_context("spawn").Pool(int(os.environ.get("WORKERS", "8"))) as pool:
        if "--still" in sys.argv:
            ids = [int(v) for v in sys.argv[sys.argv.index("--still") + 1:]]
            for i, img in zip(ids, pool.imap(frame, ((shape, pos, i) for i in ids))):
                cv2.imwrite(str(out / f"still{i:04d}.png"), img)
            return
        cmd = [os.environ.get("FFMPEG", "ffmpeg"), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
               "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an", "-map_metadata", "-1", "-c:v", "libx264",
               "-preset", "medium", "-crf", "20", "-threads", "4", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out / "input.mp4")]
        enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for img in pool.imap(frame, ((shape, pos, i) for i in range(n)), chunksize=8):
            enc.stdin.write(img.tobytes())
        enc.stdin.close()
        assert enc.wait() == 0, "ffmpeg failed"


if __name__ == "__main__":
    main()
