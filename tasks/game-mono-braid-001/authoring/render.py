#!/usr/bin/env python3
"""Render the game-mono-braid-001 video from plan.json.

    python3 render.py OUT_DIR [--still FRAME ...]

Needs numpy, opencv-python-headless and an ffmpeg binary (set FFMPEG to override).
Writes OUT_DIR/input.mp4 and OUT_DIR/truth.json. The second file holds the answer
and must stay out of environment/.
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
W, H, FPS, SUB = 1920, 1080, 30, 3       # SUB: sub-frames averaged for motion blur
CORD_R = 23.0                            # cord radius in pixels
CROSS_H = 100.0                          # length of braid taken by one crossing
TOP_Y, WORK_Y = 250.0, 640.0             # clamp and crossing point on screen at the start
COVER_Y = 552.0                          # lower edge of the cover; finished braid goes under it
MOVE, FEINT, PULL = 0.46, 0.62, 0.30     # seconds for a crossing, a feint, and pulling the braid up
INTRO, OUTRO = 3.3, 2.6
LAG = 0.16                               # the loose ends follow the hands this much later
CX = W / 2
SCALE, R = 0.5, 150.0                    # hands are shaded at half resolution; R is their size unit
TILT = cv2.getPerspectiveTransform(
    np.float32([[0, 0], [W, 0], [W, H], [0, H]]),
    np.float32([[-12, -30], [W + 8, -18], [W + 60, H + 40], [-75, H + 45]]))


# ---------------------------------------------------------------- motion
def smooth(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3 - 2 * u)


def schedule(rng):
    plan = json.loads((HERE / "plan.json").read_text())
    t, scroll, moves = INTRO, 0.0, []
    order = list(range(5))
    for gap, side, done in plan["moves"]:
        dur = (MOVE if done else FEINT) * rng.uniform(.92, 1.12)
        pull = rng.uniform(98, 124)
        moves.append({"t": t, "dur": dur, "gap": gap - 1, "side": side, "done": done, "s": WORK_Y - TOP_Y + scroll,
                      "left": order[gap - 1], "right": order[gap], "scroll": scroll, "pull": pull,
                      "peak": 1.0 if done else rng.uniform(.72, .9)})
        if done:
            order[gap - 1], order[gap] = order[gap], order[gap - 1]
        scroll += pull
        t += dur + PULL * rng.uniform(.95, 1.25)
    return {"labels": plan["start"], "moves": moves, "end": t + OUTRO, "last": t,
            "length": scroll + 80 + 940 - TOP_Y}


def progress(m, t):
    """How far the two cords have changed places, 0 to 1."""
    u = (t - m["t"]) / m["dur"]
    if m["done"]:
        return smooth(u)
    return m["peak"] * smooth(np.minimum(u, 1 - u) / .46)


def scroll_at(plan, t):
    total = 0.0
    for m in plan["moves"]:
        total += m["pull"] * float(smooth((t - m["t"] - m["dur"] - .03) / (PULL - .02)))
    return total + 80 * float(smooth((t - plan["last"] - .2) / .8))


def spacing(y):
    return 96 + 86 * smooth((y - 690) / 300)


def cords(plan, t):
    """Centre x, height z and coverage end of every cord, for each screen row."""
    y = np.arange(H, dtype=np.float32)
    s = y - TOP_Y + scroll_at(plan, t)
    lane = np.repeat(np.arange(5, dtype=np.float32)[:, None], H, 1)
    z = np.zeros((5, H), np.float32)
    for m in plan["moves"]:
        if m["t"] > t:
            break
        below = smooth((s - m["s"] + CROSS_H / 2) / CROSS_H)
        lag = LAG * np.clip((s - m["s"] - CROSS_H / 2) / 420, 0, 1)
        p = progress(m, t - lag)
        lane[m["left"]] += p * below
        lane[m["right"]] -= p * below
        up, down = (m["left"], m["right"]) if m["side"] == "L" else (m["right"], m["left"])
        if t > m["t"] + m["dur"] + LAG and not m["done"]:
            continue
        bump = np.clip(1 - np.abs(s - m["s"]) / (.8 * CROSS_H), 0, 1)
        bump = bump * bump * (3 - 2 * bump) * np.clip(p * 1.6, 0, 1)
        lift = np.sin(np.pi * np.clip(p, 0, 1)) * below
        z[up] += CORD_R * (.62 * bump + 2.0 * lift)
        z[down] -= CORD_R * .62 * bump * (1 - lift)
    x = CX + (lane - 2) * spacing(y)
    x += 2.5 * np.sin(s / 170 + np.arange(5)[:, None] * 1.7)
    return x, z, s


# ---------------------------------------------------------------- hands
# Right hand, relative to the pinch point in units of R (x right, y down, z up).
BONES = [
    ((2.0, 4.9, .7), (1.25, 2.45, .9), .52, .50),        # forearm to wrist
    ((1.20, 2.35, .9), (.66, 1.12, 1.1), .52, .42),      # palm, index side
    ((1.40, 2.35, .9), (1.24, 1.25, 1.05), .50, .38),    # palm, little-finger side
    ((.62, 1.06, 1.1), (.30, .28, 1.2), .215, .185),     # index
    ((.30, .28, 1.2), (.02, -.24, .75), .185, .150),
    ((.88, 1.04, 1.1), (.64, .10, 1.2), .215, .185),     # middle
    ((.64, .10, 1.2), (.32, -.40, .75), .185, .150),
    ((1.10, 1.08, 1.05), (.98, .24, 1.1), .20, .175),    # ring
    ((.98, .24, 1.1), (.68, -.14, .7), .175, .140),
    ((1.32, 1.22, 1.0), (1.30, .55, 1.0), .175, .150),   # little finger
    ((1.30, .55, 1.0), (1.06, .22, .65), .150, .125),
    ((.70, 2.0, 1.0), (.02, 1.0, 1.05), .27, .21),       # thumb
    ((.02, 1.0, 1.05), (-.14, .22, .7), .21, .165),
]
TIPS = [4, 6, 8, 10, 12]


def hand_target(plan, t):
    """Pinch point and openness of the left and right hand."""
    rest = [np.array([CX - 330.0, WORK_Y + 330]), np.array([CX + 330.0, WORK_Y + 330])]
    keys = [[(0.0, rest[0], 1.0)], [(0.0, rest[1], 1.0)]]
    y = WORK_Y + 34
    for m in plan["moves"]:
        if m["t"] <= t <= m["t"] + m["dur"]:
            p = float(progress(m, t))
            a, b = (CX + (m["gap"] + v - 2) * spacing(y) for v in (p, 1 - p))
            hop = 26 * math.sin(math.pi * p)
            up = 0 if m["side"] == "L" else 1
            return [np.array([a, y - (hop if up == 0 else -8)]), np.array([b, y - (hop if up == 1 else -8)])], [0.0, 0.0], up
        q = float(progress(m, m["t"] + m["dur"]))
        for k in (0, 1):
            lane0, lane1 = m["gap"] + k, m["gap"] + (q if k == 0 else 1 - q)
            keys[k] += [(m["t"], np.array([CX + (lane0 - 2) * spacing(y), y]), 0.0),
                        (m["t"] + m["dur"], np.array([CX + (lane1 - 2) * spacing(y), y]), 0.0)]
    pts, opens, side = [], [], 1
    for k in (0, 1):
        keys[k].append((plan["end"], rest[k] + [0, 500], 1.0))
        i = max(j for j, key in enumerate(keys[k]) if key[0] <= t)
        i = min(i, len(keys[k]) - 2)
        (t0, p0, o0), (t1, p1, o1) = keys[k][i], keys[k][i + 1]
        if i + 2 == len(keys[k]):
            t1 = t0 + .42                     # let go of the last crossing as fast as of the others
        if i == 0:
            t0 = t1 - .8
        u = float(smooth((t - t0) / (t1 - t0)))
        away = 0.0 if o0 + o1 else float(smooth(min(t - t0, t1 - t) / .13))
        out = np.array([(-150 if k == 0 else 150), 215.0])
        pts.append(p0 + (p1 - p0) * u + away * out)
        opens.append(max(away, o0 + (o1 - o0) * u))
    past = [m for m in plan["moves"] if m["t"] <= t]
    if past:
        side = 0 if past[-1]["side"] == "L" else 1
    return pts, opens, side


def pose(k, openness):
    mirror = -1 if k == 0 else 1
    out = []
    for i, (a, b, ra, rb) in enumerate(BONES):
        a, b = np.array(a, float), np.array(b, float)
        if i in TIPS and i != 12:
            b = b + openness * np.array([.10, -.10, .1])
        if i == 12:
            b = b + openness * np.array([-.16, .10, .1])
        out.append((a * [mirror * R, R, R], b * [mirror * R, R, R], ra * R, rb * R))
    return out


def shade_hand(bones, centre, size):
    """Colour and coverage of one hand on a half-resolution patch."""
    n = int(size * SCALE)
    ys, xs = np.mgrid[0:n, 0:n].astype(np.float32) / SCALE
    xs, ys = xs - centre[0], ys - centre[1]
    beta, total = 0.10, np.zeros((n, n), np.float32)
    cover = np.zeros((n, n), np.float32)
    for a, b, ra, rb in bones:
        d, pad = b - a, max(ra, rb) + 4
        lo = np.clip((np.minimum(a, b)[:2] - pad + centre) * SCALE, 0, n).astype(int)
        hi = np.clip((np.maximum(a, b)[:2] + pad + centre) * SCALE + 1, 0, n).astype(int)
        box = np.s_[lo[1]:hi[1], lo[0]:hi[0]]
        x, y = xs[box], ys[box]
        if not x.size:
            continue
        u = np.clip(((x - a[0]) * d[0] + (y - a[1]) * d[1]) / (d[0] ** 2 + d[1] ** 2 + 1e-6), 0, 1)
        dist2 = (x - a[0] - u * d[0]) ** 2 + (y - a[1] - u * d[1]) ** 2
        rad = ra + (rb - ra) * u
        inside = np.clip(rad - np.sqrt(dist2), 0, 2) / 2
        h = a[2] + u * d[2] + np.sqrt(np.maximum(rad ** 2 - dist2, 0))
        total[box] += np.where(inside > 0, np.exp(np.minimum(beta * h, 60)), 0)
        cover[box] = np.maximum(cover[box], inside)
    height = np.log(np.maximum(total, 1)) / beta
    height = cv2.GaussianBlur(height, (0, 0), 1.2)
    gx, gy = cv2.Sobel(height, cv2.CV_32F, 1, 0, scale=SCALE / 8), cv2.Sobel(height, cv2.CV_32F, 0, 1, scale=SCALE / 8)
    inv = 1 / np.sqrt(gx * gx + gy * gy + 1)
    light = np.clip((gx * .40 + gy * .50 + .77) * inv, 0, 1)
    col = np.float32([118, 152, 205]) * (0.40 + 0.62 * light)[..., None]
    col[..., 2] += 16 * (1 - np.clip(inv, 0, 1))
    col += 26 * (light ** 24)[..., None]
    for i in TIPS:
        a, b = bones[i][0], bones[i][1]
        d = (b - a)[:2] / (np.linalg.norm((b - a)[:2]) + 1e-6)
        c, r = b[:2] - d * bones[i][3] * .05, bones[i][3]
        px, py = xs - c[0], ys - c[1]
        nail = ((px * d[0] + py * d[1]) / (.72 * r)) ** 2 + ((-px * d[1] + py * d[0]) / (.58 * r)) ** 2
        col += np.clip((1 - nail) * 4, 0, 1)[..., None] * np.float32([26, 22, 14])
    return col, cover


# ---------------------------------------------------------------- drawing
def background():
    rng = np.random.default_rng(7)
    img = np.zeros((H, W, 3), np.float32) + np.float32([74, 84, 92])
    grain = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 70, sigmaY=1.6)
    img += (grain / grain.std() * 5)[..., None]
    img *= np.linspace(1.08, .9, W, dtype=np.float32)[None, :, None]
    return img


def cover_plate():
    rng = np.random.default_rng(9)
    tex = cv2.GaussianBlur(rng.normal(0, 14, (H, W)).astype(np.float32), (0, 0), 1.4)
    return (176 + tex)[..., None] * np.float32([.93, .97, 1])


X0, X1 = int(CX - 520), int(CX + 520)     # columns the cords can reach


def draw_cords(img, plan, t):
    x, z, s = cords(plan, t)
    slope = np.gradient(x, axis=1)
    norm = np.sqrt(1 + slope ** 2)
    xs = np.arange(X0, X1, dtype=np.float32)
    best = np.full((H, X1 - X0), -1e3, np.float32)
    col, alpha = np.zeros((H, X1 - X0, 3), np.float32), np.zeros((H, X1 - X0), np.float32)
    base = np.float32([150, 128, 92])
    for i in range(5):
        end = plan["length"] + [0, 9, -7, 5, -3][i]
        r = CORD_R * np.sqrt(np.clip((end - s) / CORD_R, 0, 1) * (2 - np.clip((end - s) / CORD_R, 0, 1)))
        r = np.maximum(r, 1e-3)[:, None]
        d = (xs[None] - x[i][:, None]) / norm[i][:, None]
        q = np.clip(d / r, -1, 1)
        inside = np.clip(r - np.abs(d) + .5, 0, 1) * ((s < end) & (s > -14))[:, None]
        nz = np.sqrt(1 - q * q)
        height = z[i][:, None] + CORD_R * nz
        nx, ny = q / norm[i][:, None], -q * (slope[i] / norm[i])[:, None]
        light = np.clip(-.40 * nx - .50 * ny + .77 * nz, 0, 1)
        twist = np.sin(2 * np.pi * (s[:, None] / 19 + .13 * i) + 2.1 * np.arcsin(q))
        shade = (.34 + .66 * light) * (1 + .085 * twist)
        c = base * shade[..., None] + 20 * (light ** 18)[..., None]
        win = (inside > 0) & (height > best)
        a = inside[..., None]
        col = np.where(win[..., None], col * (1 - a) + c * a, col)
        alpha = np.where(win, np.maximum(alpha, inside), alpha)
        best = np.where(win & (inside > .5), height, best)
    solid = np.where(best > -1e2, best, -CORD_R)
    near = cv2.GaussianBlur(solid, (0, 0), 7)
    col *= np.clip(1 - .016 * np.maximum(near - solid, 0), .55, 1)[..., None]     # contact shade
    sh = cv2.GaussianBlur(cv2.warpAffine(alpha, np.float32([[1, 0, 9], [0, 1, 13]]), (X1 - X0, H)), (0, 0), 8)
    roi = img[:, X0:X1]
    a = alpha[..., None]
    roi[:] = roi * (1 - .5 * sh)[..., None] * (1 - a) + col * a


def draw_clamp(img, plan, t):
    y = TOP_Y - scroll_at(plan, t)
    if y < -120:
        return
    fix = lambda *p: tuple(int(round(v)) for v in p)
    cv2.rectangle(img, fix(CX - 330, y - 34), fix(CX + 330, y + 22), (58, 62, 66), -1, cv2.LINE_AA)
    for i, n in enumerate(plan["labels"]):
        x = CX + (i - 2) * spacing(y)
        cv2.rectangle(img, fix(x - 36, y - 118), fix(x + 36, y - 30), (226, 236, 240), -1, cv2.LINE_AA)
        ink = np.zeros((H, W), np.uint8)
        cv2.putText(ink, str(n), fix(x - 23, y - 50), cv2.FONT_HERSHEY_DUPLEX, 2.2, 255, 5, cv2.LINE_AA)
        img *= (1 - .86 * (ink / np.float32(255)))[..., None]


def paste(img, col, cover, x0, y0, size):
    a, b, c, d = max(x0, 0), max(y0, 0), min(x0 + size, W), min(y0 + size, H)
    if a >= c or b >= d:
        return
    win = np.s_[b - y0:d - y0, a - x0:c - x0]
    sh = cv2.resize(cv2.warpAffine(cover, np.float32([[1, 0, 14], [0, 1, 22]]), (size, size)), None, fx=.25, fy=.25)
    sh = cv2.resize(cv2.GaussianBlur(sh, (0, 0), 4), (size, size))[win][..., None]
    m = cover[win][..., None]
    roi = img[b:d, a:c]
    roi[:] = roi * (1 - .42 * sh) * (1 - m) + col[win] * m


def camera(t):
    """Perspective tilt plus slight handheld drift."""
    x = 5 * math.sin(1.1 * t) + 3 * math.sin(2.9 * t + 1)
    y = 4 * math.sin(.9 * t + 2) + 3 * math.sin(3.7 * t)
    a = math.radians(.25 * math.sin(.7 * t + .5))
    c, s = math.cos(a), math.sin(a)
    cx, cy = W / 2, H / 2
    return np.array([[c, -s, cx - c * cx + s * cy + x], [s, c, cy - s * cx - c * cy + y], [0, 0, 1]]) @ TILT


CACHE = {}


def frame(args):
    plan, i = args
    if not CACHE:
        cv2.setNumThreads(1)
        CACHE.update(bg=background(), plate=cover_plate())
    acc = np.zeros((H, W, 3), np.float32)
    for k in range(SUB):
        t = (i + .5 * k / SUB) / FPS                       # shutter open for half the frame
        img = CACHE["bg"].copy()
        draw_cords(img, plan, t)
        draw_clamp(img, plan, t)
        edge = int(round((COVER_Y + 40) * float(smooth((t - 2.0) / .7)))) - 40
        if edge > 0:
            img[edge:edge + 26] *= np.linspace(.55, 1, 26, dtype=np.float32)[:, None, None]
            img[:edge] = CACHE["plate"][H - edge:]
            img[max(edge - 3, 0):edge] *= .8
        pts, opens, top = hand_target(plan, t)
        for h in ((1, 0) if top == 0 else (0, 1)):
            size = 1000
            x0, y0 = int(pts[h][0]) - (720 if h == 0 else 280), int(pts[h][1]) - 200
            col, cover = shade_hand(pose(h, opens[h]), (pts[h][0] - x0, pts[h][1] - y0), size)
            col, cover = (cv2.resize(v, (size, size), interpolation=cv2.INTER_LINEAR) for v in (col, cover))
            paste(img, col, cover, x0, y0, size)
        acc += img
    img = cv2.warpPerspective(acc / SUB, camera(i / FPS), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    noise = np.random.default_rng(1000 + i).normal(0, 2.6, (H // 2, W // 2, 3)).astype(np.float32)
    img += cv2.resize(noise, (W, H))
    return np.clip(img, 0, 255).astype(np.uint8)


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    plan = schedule(np.random.default_rng(20261227))
    n = int(plan["end"] * FPS)
    pool = get_context("spawn").Pool(int(os.environ.get("WORKERS", "8")))
    if "--still" in sys.argv:
        ids = [int(v) for v in sys.argv[sys.argv.index("--still") + 1:]]
        for i, img in zip(ids, pool.imap(frame, ((plan, i) for i in ids))):
            cv2.imwrite(str(out / f"still{i:04d}.png"), img)
        print("frames in full video:", n)
        return
    cmd = [os.environ.get("FFMPEG", "ffmpeg"), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an", "-map_metadata", "-1", "-c:v", "libx264",
           "-preset", "medium", "-crf", "25", "-threads", "4", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out / "input.mp4")]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for img in pool.imap(frame, ((plan, i) for i in range(n)), chunksize=4):
        enc.stdin.write(img.tobytes())
    enc.stdin.close()
    assert enc.wait() == 0, "ffmpeg failed"
    (out / "truth.json").write_text(json.dumps({"fps": FPS, "frames": n, "moves": [
        {k: m[k] for k in ("t", "dur", "gap", "side", "done")} for m in plan["moves"]]}))
    print("frames:", n)


if __name__ == "__main__":
    main()
