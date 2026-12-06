#!/usr/bin/env python3
"""Hindi/any-language quote status video: 720x1280, 30fps.
Background (your photo, B&W by default) defocuses->focuses, the quote text
resolves from a blurry glow to sharp white + yellow lines, ornament divider
draws in, and a gold tag ("Student Life") fades in. Slow zoom afterwards.
Needs: python3, numpy, opencv-python, Pillow (with raqm for Devanagari), ffmpeg.
"""
import argparse, os, subprocess, sys, glob
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, features

W, H, FPS = 720, 1280, 30

def find_font(cands, patterns):
    for c in cands:
        if c and os.path.exists(c): return c
    for p in patterns:
        g = sorted(glob.glob(p, recursive=True))
        if g: return g[0]
    return None

BOLD = ["/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"]
BOLD_PAT = ["/usr/share/fonts/**/*Mukta*ExtraBold*.ttf", "/usr/share/fonts/**/*Hind*Bold*.ttf",
            "/usr/share/fonts/**/NotoSansDevanagari*Bold*.ttf", "/usr/share/fonts/**/*Bold*.ttf"]
SCRIPT = ["/usr/share/fonts/truetype/freefont/FreeSerifBoldItalic.ttf"]
SCRIPT_PAT = ["/usr/share/fonts/**/*BoldItalic*.ttf", "/usr/share/fonts/**/*Italic*.ttf"]

def ease(x): x = min(max(x, 0), 1); return x*x*(3-2*x)


def mountain_bg():
    """Original motivational scene: climber with raised arms on a peak at sunrise (RGB uint8)."""
    BW, BH = int(W*1.12), int(H*1.12)
    rng = np.random.default_rng(3)
    yy = np.linspace(0, 1, BH, dtype=np.float32)[:, None, None]
    top = np.array([14, 18, 46], np.float32); mid = np.array([150, 60, 70], np.float32); low = np.array([255, 150, 50], np.float32)
    k = np.clip(yy/0.62, 0, 1)
    sky = np.where(k < 0.6, top + (mid-top)*(k/0.6), mid + (low-mid)*((k-0.6)/0.4))
    im = np.broadcast_to(sky, (BH, BW, 3)).copy()
    for _ in range(90):  # stars in the upper sky
        x, y = int(rng.integers(0, BW)), int(rng.integers(0, int(BH*0.3)))
        cv2.circle(im, (x, y), 1, (230, 230, 255), -1)
    sx, sy = int(BW*0.5), int(BH*0.60)
    gy, gx = np.mgrid[0:BH, 0:BW].astype(np.float32)
    d = np.sqrt((gx-sx)**2 + (gy-sy)**2)
    im += (np.exp(-d/230)[..., None]*np.array([255, 170, 70], np.float32)*0.9)
    cv2.circle(im, (sx, sy), 62, (255, 236, 190), -1)
    im = cv2.GaussianBlur(im, (0, 0), 1.2)
    def ridge(base, amp, seed, col):
        r = np.random.default_rng(seed); n = 14
        pts = r.uniform(-amp, amp, n); xs = np.linspace(0, BW, n)
        xx = np.arange(BW); line = base + np.interp(xx, xs, pts) + 12*np.sin(xx/37.0+seed)
        poly = np.array([[x, y] for x, y in zip(xx, line)] + [[BW, BH], [0, BH]], np.int32)
        cv2.fillPoly(im, [poly], col)
    ridge(BH*0.62, 60, 1, (95, 50, 90)); ridge(BH*0.68, 70, 2, (62, 34, 70)); ridge(BH*0.74, 60, 5, (34, 20, 48))
    # foreground peak + climber silhouette
    px, py = int(BW*0.52), int(BH*0.665)
    peak = np.array([[0, BH], [0, int(BH*0.80)], [int(BW*0.25), int(BH*0.74)], [px-90, py+80], [px-25, py+8], [px, py],
                     [px+30, py+10], [px+120, py+85], [int(BW*0.78), int(BH*0.76)], [BW, int(BH*0.80)], [BW, BH]], np.int32)
    col = (10, 8, 18); cv2.fillPoly(im, [peak], col)
    h = 150; hx, hy = px, py+4                                    # figure standing at the summit
    cv2.circle(im, (hx, hy-int(h*0.88)), 13, col, -1)             # head
    cv2.fillPoly(im, [np.array([[hx-14, hy-int(h*0.78)], [hx+14, hy-int(h*0.78)], [hx+10, hy-int(h*0.42)], [hx-10, hy-int(h*0.42)]], np.int32)], col)
    cv2.line(im, (hx-6, hy-int(h*0.42)), (hx-16, hy), col, 11); cv2.line(im, (hx+6, hy-int(h*0.42)), (hx+16, hy), col, 11)
    cv2.line(im, (hx-12, hy-int(h*0.74)), (hx-52, hy-int(h*1.08)), col, 9)  # arms raised in victory
    cv2.line(im, (hx+12, hy-int(h*0.74)), (hx+52, hy-int(h*1.08)), col, 9)
    im = cv2.GaussianBlur(im, (0, 0), 0.8)
    return np.clip(im, 0, 255).astype(np.uint8)

def rays_layer(cx, cy):
    BW = int(W*1.6); yy, xx = np.mgrid[0:BW, 0:BW].astype(np.float32)
    ang = np.arctan2(yy-BW/2, xx-BW/2); r = np.sqrt((xx-BW/2)**2 + (yy-BW/2)**2)
    m = (np.sin(ang*9) + np.sin(ang*17+1.3)*0.7 + np.sin(ang*31+2.1)*0.4)
    m = np.clip(m*0.35+0.15, 0, 1)*np.exp(-r/(BW*0.34))
    return m.astype(np.float32)

def fetch(path):
    if path and path.startswith('http'):
        import urllib.request; dst = '_bg_download.jpg'; urllib.request.urlretrieve(path, dst); return dst
    return path

def make_bg(path, bw):
    path = fetch(path)
    if path == 'mountain': return mountain_bg()
    if path:
        im = cv2.imread(path)
        if im is None: sys.exit("cannot read --bg image")
        im = cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
        h, w = im.shape[:2]; s = max(W/w, H/h) * 1.12      # 12% margin for zoom
        im = cv2.resize(im, (int(w*s)+1, int(h*s)+1), interpolation=cv2.INTER_AREA)
        y0, x0 = (im.shape[0]-int(H*1.12))//2, (im.shape[1]-int(W*1.12))//2
        im = im[y0:y0+int(H*1.12), x0:x0+int(W*1.12)]
    else:  # procedural dark bokeh
        rng = np.random.default_rng(7)
        im = np.zeros((int(H*1.12), int(W*1.12), 3), np.float32)
        yy = np.linspace(0, 1, im.shape[0])[:, None]
        im += (40 + 50*(1-yy))[..., None]
        for _ in range(40):
            c = (int(rng.integers(0, im.shape[1])), int(rng.integers(0, im.shape[0])))
            cv2.circle(im, c, int(rng.integers(20, 70)), (int(rng.integers(60, 140)),)*3, -1)
        im = cv2.GaussianBlur(im, (0, 0), 25).astype(np.uint8)
    if bw:
        g = cv2.cvtColor(im, cv2.COLOR_RGB2GRAY); im = cv2.cvtColor(g, cv2.COLOR_GRAY2RGB)
    im = im.astype(np.float32)
    # vignette + darken top for text legibility
    hh, ww = im.shape[:2]
    yy, xx = np.mgrid[0:hh, 0:ww].astype(np.float32)
    v = 1 - 0.55*(((xx-ww/2)/(ww/2))**2 + ((yy-hh/2)/(hh/2))**2)/2
    top = 0.65 + 0.35*np.clip(yy/(hh*0.45), 0, 1)
    return np.clip(im*(v*top)[..., None]*0.9, 0, 255).astype(np.uint8)

def text_layer(lines, font, size_px, color, y, stroke=0, spacing=1.35):
    """RGBA float layer with centered lines starting at y; returns (layer, bottom_y)."""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    f = ImageFont.truetype(font, size_px, layout_engine=ImageFont.Layout.RAQM)
    for ln in lines:
        wd = d.textlength(ln, font=f)
        while wd > W-70 and size_px > 20:          # shrink to fit
            size_px -= 2; f = ImageFont.truetype(font, size_px, layout_engine=ImageFont.Layout.RAQM)
            wd = d.textlength(ln, font=f)
        d.text(((W-wd)/2, y), ln, font=f, fill=color, stroke_width=stroke, stroke_fill=color)
        y += int(size_px*spacing)
    return np.asarray(lay).astype(np.float32)/255, y

def divider(color, y, prog):
    lay = np.zeros((H, W, 4), np.float32)
    half = int(150*ease(prog)); cx = W//2
    if half > 2:
        for x in range(cx-half, cx+half):
            a = 1 - abs(x-cx)/half*0.85
            lay[y-1:y+1, x] = (*color, a)
        cv2.circle(lay, (cx, y), 5, (*color, 1), -1)
        cv2.circle(lay, (cx-14, y), 3, (*color, 1), -1); cv2.circle(lay, (cx+14, y), 3, (*color, 1), -1)
    return lay

def over(base, lay, alpha=1.0):
    a = lay[..., 3:4]*alpha
    return base*(1-a) + lay[..., :3]*255*a

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--line1", required=True, help="white line(s); use | to split into multiple lines")
    ap.add_argument("--line2", default="", help="yellow line(s); use | to split")
    ap.add_argument("--tag", default="", help="gold script tag, e.g. 'Student Life'")
    ap.add_argument("--bg", help="background photo (jpg/png); 'mountain' = built-in motivational sunrise scene; none = dark bokeh")
    ap.add_argument("--color-bg", action="store_true", help="keep photo colors (default: B&W)")
    ap.add_argument("--accent", default="255,196,0", help="R,G,B of yellow line/tag/divider")
    ap.add_argument("--music", help="audio file (mp3/m4a/wav); you must own the rights")
    ap.add_argument("--duration", type=float, default=14.0)
    ap.add_argument("--font", help="TTF with your script's glyphs (Devanagari: Mukta/Hind/Noto)")
    ap.add_argument("--tag-font"); ap.add_argument("--size", type=int, default=46)
    ap.add_argument("--tag-pos", default="right", choices=["right", "center", "left"])
    ap.add_argument("--out", default="quote.mp4"); ap.add_argument("--preview", help="comma times, writes prev_T.png")
    a = ap.parse_args()
    if not features.check("raqm"): print("warning: Pillow has no raqm; Devanagari matras may render wrongly", file=sys.stderr)
    bold = a.font or find_font(BOLD, BOLD_PAT); script = a.tag_font or find_font(SCRIPT, SCRIPT_PAT) or bold
    acc = tuple(int(v)/255 for v in a.accent.split(",")); white = (1, 1, 1)
    l1 = [s.strip() for s in a.line1.split("|")]; l2 = [s.strip() for s in a.line2.split("|") if s.strip()]
    bg = make_bg(a.bg, not a.color_bg and a.bg != 'mountain')
    y0 = 150
    t1, yy = text_layer(l1, bold, a.size, (255,)*3, y0, stroke=1)
    t2, yy = text_layer(l2, bold, a.size, tuple(int(c*255) for c in acc), yy+2, stroke=1) if l2 else (np.zeros((H,W,4),np.float32), yy)
    div_y = yy + 14
    tag = np.zeros((H, W, 4), np.float32)
    if a.tag:
        tg, _ = text_layer([a.tag], script, 64, tuple(int(c*255) for c in acc), 0, stroke=1)
        ys, xs = np.where(tg[..., 3] > 0.05); crop = tg[ys.min():ys.max()+1, xs.min():xs.max()+1]
        ch, cw = crop.shape[:2]; cx = {"right": int(W*0.72), "center": W//2, "left": int(W*0.28)}[a.tag_pos]
        ty = int(H*0.355)
        x0 = min(max(cx-cw//2, 10), W-cw-10); tag[ty:ty+ch, x0:x0+cw] = crop
        # underline swoosh
        cv2.line(tag, (x0+10, ty+ch+8), (x0+cw-10, ty+ch+4), (*acc, 1), 3, cv2.LINE_AA)
    T = a.duration; N = int(T*FPS); R = 2.6
    mtn = (a.bg == 'mountain')
    if mtn: rays = rays_layer(0, 0)
    if True:
        rg = np.random.default_rng(11)
        embers = [(rg.uniform(0, W), rg.uniform(0, H+40), rg.uniform(25, 90), int(rg.integers(1, 4)), rg.uniform(0, 6.28)) for _ in range(70)]
    def sample(lay, n):
        ys_, xs_ = np.where(lay[..., 3] > 0.5)
        if len(xs_) == 0: return []
        r_ = np.random.default_rng(5); idx = r_.choice(len(xs_), min(n, len(xs_)), replace=False)
        return [(int(xs_[i]), int(ys_[i]), r_.uniform(-1, 1), r_.uniform(-1, 1)) for i in idx]
    pts1, pts2, ptsg = sample(t1, 650), sample(t2, 650), sample(tag, 380)
    A_all = np.clip(np.maximum(np.maximum(t1[..., 3], t2[..., 3]), tag[..., 3]), 0, 1)
    glowT = cv2.GaussianBlur(tag, (0, 0), 12)
    YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)
    rng_g = np.random.default_rng(1)
    def frame(t):
        p = ease(t/R); z = 1.0 + 0.035*(t/T)
        M = np.float32([[z, 0, (W-W*z)/2 + 26*(t/T-0.5)], [0, z, (H-H*z)/2]])
        off_y, off_x = (bg.shape[0]-H)//2, (bg.shape[1]-W)//2
        f = cv2.warpAffine(bg[off_y:off_y+H, off_x:off_x+W], M, (W, H), flags=cv2.INTER_LINEAR).astype(np.float32)
        br = (1-p)*28
        if br > 0.5: f = cv2.GaussianBlur(f, (0, 0), br)
        f *= 0.82 + 0.18*p
        # text: bokeh rings converge into sharp text (like the reference style)
        for lay, st, dur, pts, rcol in ((t1, 0.0, 2.3, pts1, (255, 255, 255)), (t2, 0.25, 2.3, pts2, tuple(int(c*255) for c in acc))):
            q = ease((t-st)/dur)
            if q <= 0: continue
            if q < 1:
                ring = np.zeros((H, W, 3), np.float32); rad = 1 + 13*(1-q)**1.4
                for (px_, py_, jx, jy) in pts:
                    c = (int(px_+jx*(1-q)*18), int(py_+jy*(1-q)*18))
                    cv2.circle(ring, c, int(rad), rcol, 1, cv2.LINE_AA)
                    cv2.circle(ring, c, max(1, int(rad*0.5)), tuple(v*0.35 for v in rcol), -1, cv2.LINE_AA)
                f += cv2.GaussianBlur(ring, (0, 0), 0.8)*(0.9*(1-q)**0.5)*1.0
            sharp = np.clip((q-0.55)/0.45, 0, 1)
            if sharp > 0: f = over(f, lay, sharp)
        dq = ease((t-1.4)/1.4)
        if dq > 0: f = over(f, divider(acc, div_y, dq), 1)
        tq = ease((t-1.2)/2.2)
        if a.tag and tq > 0:
            if tq < 1:
                ring = np.zeros((H, W, 3), np.float32); rad = 1 + 11*(1-tq)**1.4
                for (px_, py_, jx, jy) in ptsg:
                    c = (int(px_+jx*(1-tq)*16), int(py_+jy*(1-tq)*16))
                    cv2.circle(ring, c, int(rad), (255, 150, 30), 1, cv2.LINE_AA)
                f += cv2.GaussianBlur(ring, (0, 0), 1.2)*(1.3*(1-tq)**0.5)
            sh = np.clip((tq-0.5)/0.5, 0, 1)
            if sh > 0:
                f = over(f, glowT, 0.55*sh*(0.7+0.3*np.sin(t*2.5)))
                f = over(f, tag, sh)
        # shine sweep across all text every ~4 s after reveal
        if t > 3.0:
            ph = ((t-3.0) % 4.0)/1.3
            if ph < 1:
                pos = -200 + ph*(W+400)
                band = np.exp(-(((XX + YY*0.35) - pos)/38.0)**2)
                f += (band*A_all)[..., None]*np.array([255, 245, 210], np.float32)*0.75
        # reveal flash + soft film grain
        fl = np.exp(-((t-2.4)/0.12)**2)*28
        if fl > 0.5: f += fl
        f += rng_g.normal(0, 1.6, (H, W, 1)).astype(np.float32)
        if mtn:
            rot = cv2.getRotationMatrix2D((rays.shape[1]/2, rays.shape[0]/2), 4*t, 1)
            rr = cv2.warpAffine(rays, rot, (rays.shape[1], rays.shape[0]))
            ox, oy = int(W*0.5*z)-rr.shape[1]//2, int(H*0.60*z)-rr.shape[0]//2
            crop = np.zeros((H, W), np.float32)
            xs0, ys0 = max(ox, 0), max(oy, 0); xe, ye = min(ox+rr.shape[1], W), min(oy+rr.shape[0], H)
            crop[ys0:ye, xs0:xe] = rr[ys0-oy:ye-oy, xs0-ox:xe-ox]
            f += crop[..., None]*np.array([255, 190, 110], np.float32)*0.28*ease(t/2)
        if True:
            lk = 0.5+0.5*np.sin(t*0.9)
            gx = np.linspace(0, 1, W, dtype=np.float32)[None, :, None]; gy = np.linspace(1, 0, H, dtype=np.float32)[:, None, None]
            f += (gx*gy)**1.5*np.array([255, 170, 90], np.float32)*(0.10+0.12*lk)*ease(t/2)   # warm light leak
            em = np.zeros((H, W, 3), np.float32)
            for (ex, ey, sp, sz, ph) in embers:
                yv = (ey - sp*t) % (H+40) - 20; xv = ex + 14*np.sin(t*1.3+ph)
                tw = 0.5+0.5*np.sin(t*4+ph)
                cv2.circle(em, (int(xv), int(yv)), sz, (255*tw, 170*tw, 60*tw), -1, cv2.LINE_AA)
            f += cv2.GaussianBlur(em, (0, 0), 2.2)*1.6*ease((t-0.5)/2)
        return np.ascontiguousarray(np.clip(f, 0, 255).astype(np.uint8)[..., ::-1])  # BGR
    if a.preview:
        for s in a.preview.split(","):
            cv2.imwrite(f"prev_{s}.png", frame(float(s)))
        return
    tmp = a.out + ".tmp.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if a.music: cmd += ["-i", a.music, "-af", f"afade=t=in:d=1,afade=t=out:st={T-1.5}:d=1.5", "-c:a", "aac", "-b:a", "160k", "-shortest"]
    cmd += ["-c:v", "libx264", "-crf", "24", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-t", str(T), "-movflags", "+faststart", tmp]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(N): pr.stdin.write(frame(i/FPS).tobytes())
    pr.stdin.close()
    if pr.wait() != 0: sys.exit("ffmpeg failed")
    os.replace(tmp, a.out); print("wrote", a.out)

if __name__ == "__main__": main()
