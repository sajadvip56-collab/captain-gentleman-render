#!/usr/bin/env python3
"""Captain Gentleman plates: graded slow-mo plate, rembg subject mask, depth-of-field plate
(sharp masked subject over blurred background) and X-ray plate (X-ray ONLY inside the subject mask)."""
import json, os, subprocess, sys
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

W, H, FPS = 1920, 1080, 30
MW, MH = 640, 360
GRADE = ("eq=contrast=1.07:saturation=1.05:gamma=0.98,"
         "colorbalance=rs=-0.03:gs=0.0:bs=0.05:rm=0.02:gm=0.0:bm=-0.02:rh=0.08:gh=0.03:bh=-0.07,"
         "curves=all='0/0.015 0.08/0.075 0.25/0.24 0.5/0.52 0.85/0.88 1/0.985'")  # shadows lifted just enough, blacks kept rich

def run(cmd):
    subprocess.run(cmd, check=True)

def frames(path, w, h):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-"], stdout=subprocess.PIPE)
    n = w * h * 3
    while True:
        b = p.stdout.read(n)
        if len(b) < n:
            break
        yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    p.wait()

def writer(path):
    return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                             "-c:v", "libx264", "-crf", "12", "-preset", "medium", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)

def blur_bg(fr, m=None):
    """Defocused background. Normalised convolution excludes the subject so no ghost/halo of the
    character is smeared into the background around the silhouette."""
    small = np.asarray(Image.fromarray(fr).resize((480, 270), Image.BILINEAR), np.float32)
    if m is None:
        out = ndimage.gaussian_filter(small, (5, 5, 0))
    else:
        ms = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize((480, 270), Image.BILINEAR), np.float32) / 255.0
        wgt = np.clip(1.0 - ms * 1.15, 0, 1)
        num = ndimage.gaussian_filter(small * wgt[..., None], (9, 9, 0))
        den = ndimage.gaussian_filter(wgt, 9)[..., None] + 1e-4
        fill = num / den
        small = small * wgt[..., None] + fill * (1 - wgt[..., None])
        out = ndimage.gaussian_filter(small, (5, 5, 0))
    im = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    return np.asarray(im.resize((W, H), Image.BICUBIC), np.float32)

def xray(fr, m):
    f = fr.astype(np.float32) / 255.0
    g = 0.299 * f[..., 0] + 0.587 * f[..., 1] + 0.114 * f[..., 2]
    inv = 1.0 - g
    gs = ndimage.gaussian_filter(g, 1.2)
    e = np.hypot(ndimage.sobel(gs, 0), ndimage.sobel(gs, 1))
    e = np.clip(e / (np.percentile(e, 99) + 1e-6), 0, 1)
    glow = ndimage.gaussian_filter(e, 4) * 0.8
    yy = np.arange(H, dtype=np.float32)[:, None]
    scan = 0.86 + 0.14 * np.sin(yy * np.pi / 2.5)
    base = inv ** 1.4
    r = (base * 0.18 + e * 0.55 + glow * 0.25) * scan
    gch = (base * 0.80 + e * 0.95 + glow * 0.70) * scan
    b = (base * 1.00 + e * 1.00 + glow * 0.90) * scan
    out = np.stack([r, gch, b], -1)
    # luminous rim on the silhouette edge
    rim = np.clip(ndimage.gaussian_filter(m, 3) - ndimage.gaussian_filter(m, 9), 0, 1)[..., None] * 2.2
    out = out + rim * np.array([0.4, 1.0, 1.0], np.float32)
    return np.clip(out, 0, 1) * 255.0

DEFAULT_LIGHT = {"bg_glow_rgb": [40, 255, 120], "bg_glow_strength": 0.30, "key_rgb": [255, 255, 255], "key_side": "left", "key_strength": 0.10}

def light_maps(light):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    g = np.exp(-(((xx - W * 0.5) / (W * 0.33)) ** 2 + ((yy - H * 0.40) / (H * 0.45)) ** 2))
    glow = (g[..., None] * np.array(light["bg_glow_rgb"], np.float32)[None, None] / 255.0 * light["bg_glow_strength"]).astype(np.float32)
    kx = (1 - xx / W) if light.get("key_side", "left") == "left" else (xx / W)
    key = (0.45 + 0.55 * kx) * (1 - 0.35 * yy / H)
    keyc = (key[..., None] * np.array(light["key_rgb"], np.float32)[None, None] / 255.0 * light["key_strength"]).astype(np.float32)
    return glow, keyc

def build(clip_id, src, workdir, n_frames, hook_frames=90, start_frac=0.5, force=False, light=None):
    light = light or DEFAULT_LIGHT
    glow, keyc = light_maps(light)
    os.makedirs(workdir, exist_ok=True)
    slow = os.path.join(workdir, "slow_graded.mp4")
    if force or not os.path.exists(slow):
        run(["ffmpeg", "-v", "error", "-y", "-i", src, "-an", "-vf",
             "scale=1280:720:flags=lanczos,setpts=2.0*PTS,minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,"
             f"scale={W}:{H}:flags=lanczos,{GRADE},format=yuv420p", "-r", "30", "-c:v", "libx264", "-crf", "12", slow])
    nslow = int(subprocess.check_output(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", slow]).decode().strip())
    masks_p = os.path.join(workdir, "masks.npy")
    if force or not os.path.exists(masks_p):
        from rembg import new_session, remove
        sess = new_session("u2net_human_seg")
        ms = []
        for fr in frames(slow, MW, MH):
            m = remove(Image.fromarray(fr), session=sess, only_mask=True)
            ms.append(np.asarray(m, np.float32) / 255.0)
        ms = np.stack(ms)
        ms = ndimage.uniform_filter1d(ms, 3, axis=0)  # temporal smoothing (anti-flicker)
        np.save(masks_p, ms.astype(np.float16))
    ms = np.load(masks_p).astype(np.float32)
    start = int(start_frac * (nslow - 1))
    if start + hook_frames > nslow:
        start = max(0, nslow - hook_frames)
    dof_slow = os.path.join(workdir, "dof_slow.mp4")
    xray_p = os.path.join(workdir, "xray_hook.mp4")
    lj = os.path.join(workdir, "light.json")
    stale = not os.path.exists(lj) or json.load(open(lj)) != light
    json.dump(light, open(lj, "w"))
    if force or stale or not (os.path.exists(dof_slow) and os.path.exists(xray_p)):
        wd, wx = writer(dof_slow), writer(xray_p)
        for i, fr in enumerate(frames(slow, W, H)):
            m = np.asarray(Image.fromarray((ms[i] * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3)), np.float32) / 255.0
            m = np.clip((m - 0.08) / 0.84, 0, 1)                # slight choke: clean feathered edge, no halo
            bg = blur_bg(fr, m)
            bg = 255.0 - (255.0 - bg) * (1.0 - glow)          # green (or daily) background glow, screen blend, background only
            f = fr.astype(np.float32)
            f = f + (255.0 - f) * keyc                          # white key light shaping the character (inside mask only)
            m3 = m[..., None]
            wd.stdin.write(np.clip(f * m3 + bg * (1 - m3), 0, 255).astype(np.uint8).tobytes())
            if start <= i < start + hook_frames:
                xr = xray(fr, m)
                wx.stdin.write(np.clip(xr * m3 + bg * (1 - m3), 0, 255).astype(np.uint8).tobytes())
        for w in (wd, wx):
            w.stdin.close(); w.wait()
    # long ping-pong plate starting at the hook frame (no duplicated frames at turns)
    long_p = os.path.join(workdir, "dof_long.mp4")
    first = nslow - start
    segs, total = ["A"], first
    while total < n_frames:
        segs.append("R" if segs[-1] in ("A", "F") else "F")
        total += nslow - 1
    nR, nF = segs.count("R"), segs.count("F")
    fc = f"[0:v]split={1 + nR + nF}" + "".join(f"[s{k}]" for k in range(1 + nR + nF)) + ";"
    fc += f"[s0]trim=start_frame={start},setpts=PTS-STARTPTS[A];"
    k, labels, ri, fi = 1, [], 0, 0
    for sname in segs:
        if sname == "A":
            labels.append("[A]"); continue
        if sname == "R":
            fc += f"[s{k}]reverse,trim=start_frame=1,setpts=PTS-STARTPTS[R{ri}];"; labels.append(f"[R{ri}]"); ri += 1
        else:
            fc += f"[s{k}]trim=start_frame=1,setpts=PTS-STARTPTS[F{fi}];"; labels.append(f"[F{fi}]"); fi += 1
        k += 1
    fc += "".join(labels) + f"concat=n={len(labels)}:v=1:a=0,trim=end_frame={n_frames},setpts=PTS-STARTPTS[out]"
    run(["ffmpeg", "-v", "error", "-y", "-i", dof_slow, "-filter_complex", fc, "-map", "[out]", "-r", "30",
         "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", "-g", "15", long_p])
    xray_g = os.path.join(workdir, "xray_hook_g.mp4")
    run(["ffmpeg", "-v", "error", "-y", "-i", xray_p, "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", "-g", "15", xray_g])
    return {"slow_frames": nslow, "hook_start_slow_frame": start, "dof_long": long_p, "xray_hook": xray_g, "segments": segs}

if __name__ == "__main__":
    print(json.dumps(build(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]))))
