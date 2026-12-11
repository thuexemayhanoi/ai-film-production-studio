#!/usr/bin/env python3
"""Sync proof / animatic: draw every character of a director build as a simple 2D head whose mouth follows
mouth.json (jaw open, width, blinks), highlight the speaker, burn the script subtitles, and mux mix.m4a.

  python voice/preview.py BUILD_DIR [--out BUILD_DIR/preview.mp4] [--w 1280 --h 720 --fps 30]

It is a QA artefact, not a look: renderers (Blender, Lemo/three.js, Remotion, 2D) read the same timeline.json +
mouth.json. Output: H.264 yuv420p BT.709, AAC 48 kHz, +faststart.
"""
import argparse, json, os, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser(); ap.add_argument('build'); ap.add_argument('--out'); ap.add_argument('--w', type=int, default=1280)
ap.add_argument('--h', type=int, default=720); ap.add_argument('--fps', type=int, default=30); a = ap.parse_args()
B = a.build; T = json.load(open(os.path.join(B, 'timeline.json'))); M = json.load(open(os.path.join(B, 'mouth.json')))
W, H, FPS = a.w, a.h, a.fps; out = a.out or os.path.join(B, 'preview.mp4')
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
fs, fn = ImageFont.truetype(FONT, 30), ImageFont.truetype(FONT, 20)
who = [w for w in T['cast'] if not T['cast'][w].get('narrator')]
narr = [w for w in T['cast'] if T['cast'][w].get('narrator')]
cols = ['#e07a5f', '#3d7ea6', '#81b29a', '#f2cc8f', '#9b5de5', '#f15bb5']
X = {w: int(W * (i + 1) / (len(who) + 1)) for i, w in enumerate(who)}
srt = [(l['t0'], l['t1'] + .25, l['who'], l['text']) for l in T['lines']]
bg = Image.new('RGB', (W, H), '#1d2230'); d0 = ImageDraw.Draw(bg)
for y in range(H): d0.line([(0, y), (W, y)], fill=(29 + y * 20 // H, 34 + y * 18 // H, 48 + y * 10 // H))


def at(w, key, t):
    m = M.get(w); i = int(t * m['fps']) if m else 0
    return m[key][i] if m and 0 <= i < len(m[key]) else 0.0


p = subprocess.Popen(['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                      '-r', str(FPS), '-i', '-', '-i', os.path.join(B, 'mix.m4a'), '-map', '0:v', '-map', '1:a', '-c:v', 'libx264',
                      '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709',
                      '-color_trc', 'bt709', '-c:a', 'copy', '-shortest', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
n = int(T['duration'] * FPS)
for f in range(n):
    t = f / FPS; im = bg.copy(); d = ImageDraw.Draw(im)
    cur = next((s for s in srt if s[0] <= t < s[1]), None)
    for i, w in enumerate(who):
        x, y, r = X[w], int(H * .42), int(min(W / (len(who) + 1) * .32, 110)); speaking = cur and cur[2] == w
        c = cols[i % len(cols)]
        if speaking: d.ellipse([x - r - 10, y - r - 10, x + r + 10, y + r + 10], outline='#ffffff', width=4)
        d.ellipse([x - r, y - r, x + r, y + r], fill=c)
        bl = at(w, 'blink', t); eh = max(2, int(r * .16 * (1 - bl)))
        for ex in (-.35, .35): d.ellipse([x + ex * r - r * .1, y - r * .2 - eh, x + ex * r + r * .1, y - r * .2 + eh], fill='#111')
        op, wd = at(w, 'open', t), at(w, 'wide', t); mw, mh = r * (.32 + .18 * wd), max(3, r * .42 * op)
        d.ellipse([x - mw, y + r * .35 - mh / 2, x + mw, y + r * .35 + mh / 2], fill='#3a0d0d')
        d.text((x, y + r + 26), w, font=fn, fill='#ffffff' if speaking else '#9aa3b5', anchor='mm')
    if cur and cur[2] in narr: d.text((W // 2, int(H * .1)), f'{cur[2]} (kể)', font=fn, fill='#f2cc8f', anchor='mm')
    if cur:
        txt = cur[3].replace('[cười] ', ''); lines, line = [], ''
        for wd_ in txt.split():
            if d.textlength(line + ' ' + wd_, font=fs) > W * .86: lines.append(line); line = wd_
            else: line = (line + ' ' + wd_).strip()
        lines.append(line)
        for k, ln in enumerate(lines[-2:]):
            yy = H - 70 - (len(lines[-2:]) - 1 - k) * 40
            d.text((W // 2, yy), ln, font=fs, fill='#ffffff', anchor='mm', stroke_width=3, stroke_fill='#000000')
    p.stdin.write(im.tobytes())
p.stdin.close(); p.wait(); print(out, p.returncode)
