#!/usr/bin/env python3
"""Build the Jinka birthday surprise page (single self-contained HTML file).

Editorial choices:
- Every photo is graded to one consistent look (brightness/contrast/saturation/warm tint/vignette).
- Face-aware crop to a uniform 4:5 portrait so polaroid cards look aligned.
- Sideways group photos are rotated to upright first.
- The childhood passport photo is first perspective-cropped out of the dark screen, then graded.
"""
import base64, binascii, io, os
import numpy as np
import cv2
from PIL import Image, ImageEnhance, ImageOps

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOADS = os.environ.get('UPLOADS_DIR', '/home/user/uploads')
ASSETS = os.path.join(OUT_DIR, 'assets')
CHILD_ASSET = os.path.join(ASSETS, 'childhood-inner.jpg')
os.makedirs(ASSETS, exist_ok=True)

# ---------- photo editing ----------
TARGET_RATIO = 0.8  # 4:5 portrait (w/h)

def detect_faces(npimg):
    try:
        gray = cv2.cvtColor(npimg, cv2.COLOR_RGB2GRAY)
        det = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        faces = det.detectMultiScale(gray, 1.13, 4, minSize=(48, 48))
        if len(faces):
            faces = [tuple(f) for f in faces]
            faces.sort(key=lambda f: -f[2]*f[3])
            return faces[0]  # x,y,w,h
    except Exception:
        pass
    return None

def crop_to_ratio(im, ratio=TARGET_RATIO, face_aware=True):
    w, h = im.size
    r = w / h
    if r > ratio:
        new_w, new_h = int(h * ratio), h
    else:
        new_w, new_h = w, int(w / ratio)
    arr = np.array(im.convert('RGB'))
    if face_aware:
        face = detect_faces(arr)
    else:
        face = None
    if face is not None:
        fx, fy, fw, fh = face
        px = fx + fw / 2
        py = fy + fh / 2
        left = px - new_w / 2
        top  = py - 0.38 * new_h          # face sits ~38% from the top
        left = max(0, min(left, w - new_w))
        top  = max(0, min(top, h - new_h))
    else:
        left = (w - new_w) / 2
        top  = max(0, int((h - new_h) * 0.30))
    box = (int(left), int(top), int(left + new_w), int(top + new_h))
    return im.crop(box)

def make_vignette(size, strength=0.32, gamma=1.3):
    w, h = size
    y, x = np.mgrid[0:h, 0:w]
    cx, cy = w / 2, h / 2
    maxd = (w * w / 4 + h * h / 4) ** 0.5
    d = (np.sqrt((x - cx) ** 2 + (y - cy) ** 2) / maxd) ** gamma
    mask = (1 - strength * np.clip(d, 0, 1) ** 0.85)
    mask = np.clip(mask, 0, 1)
    return mask

def grade(im):
    im = im.convert('RGB')
    # brightness
    im = ImageEnhance.Brightness(im).enhance(1.05)
    # contrast
    im = ImageEnhance.Contrast(im).enhance(1.06)
    # saturation
    im = ImageEnhance.Color(im).enhance(1.13)
    # warm gold tint
    warm = Image.new('RGB', im.size, (255, 188, 128))
    im = Image.blend(im, warm, 0.065)
    # sharpen
    im = ImageEnhance.Sharpness(im).enhance(1.16)
    # vignette
    arr = np.array(im).astype(np.float32)
    mask = make_vignette((im.size[0], im.size[1]))[..., None]
    arr = arr * mask
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    return im

def process_photo(src, dst, max_w=1000, q=86, rotate90=False, face_aware=True, target=TARGET_RATIO, pre_crop_bottom=None):
    im = Image.open(src)
    im = ImageOps.exif_transpose(im)
    if rotate90:
        im = im.transpose(Image.ROTATE_90)  # 90° CCW for sideways group photos
    if pre_crop_bottom is not None:
        # remove the bottom band of the source (e.g. phone watermark) before cropping
        w, h = im.size
        keep = int(h * (1 - pre_crop_bottom))
        im = im.crop((0, 0, w, keep))
    if target is not None:
        im = crop_to_ratio(im, target, face_aware)
    w, h = im.size
    if w > max_w:
        im = im.resize((max_w, int(h * max_w / w)), Image.LANCZOS)
    im = grade(im)
    im.save(dst, 'JPEG', quality=q, optimize=True, progressive=True)

def uri_of(path):
    with open(path, 'rb') as f:
        data = f.read()
    return 'data:image/jpeg;base64,' + base64.b64encode(data).decode()

def sticker_uri(path, max_dim=320, q=86):
    im = Image.open(path)
    im = ImageOps.exif_transpose(im)
    w, h = im.size
    m = max(w, h)
    if m > max_dim:
        s = max_dim / m
        im = im.resize((int(w*s), int(h*s)), Image.LANCZOS)
    if im.mode != 'RGB':
        im = im.convert('RGB')
    buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=q, optimize=True)
    return 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()

# ---------- process all photos into assets/ ----------
PHOTO = lambda name: os.path.join(OUT_DIR, 'assets', name)

def maybe_process(src, dst, **kwargs):
    """Process src into dst only when dst is missing (or FORCE_REPROCESS=1) and src exists."""
    if os.path.exists(dst) and os.environ.get('FORCE_REPROCESS') != '1':
        return
    if os.path.exists(src):
        process_photo(src, dst, **kwargs)
    elif not os.path.exists(dst):
        raise FileNotFoundError(f'Missing source {src} and processed asset {dst}')

# hero — golden hour
maybe_process(os.path.join(UPLOADS, 'IMG_20261116_163505.jpg'), PHOTO('hero.jpg'), max_w=1000, q=86)

# memory wall
wall = [
    ('IMG_20261023_174918.jpg',  'wall-1.jpg', 'Sophisticated 💅',  860, -2.5),
    ('IMG_20261023_174810_1.jpg','wall-2.jpg', 'In a class of her own ✨', 860,  2.5),
    ('IMG_20260408_143848.jpg',  'wall-3.jpg', 'Cuteness overload 🥰', 860, -2.5),
    ('Snapchat-1609943067.jpg',  'wall-4.jpg', 'The arm 😄',          860,  2.5),
    ('Snapchat-501719935.jpg',   'wall-5.jpg', 'Blush mode activated 😌', 860, -2.5),
    ('Snapchat-1099977367.jpg',  'wall-6.jpg', 'The tiger moment 🐯', 900,  2.5),
]
for src, dst, caption, max_w, rot in wall:
    # Preserve full frame (no 4:5 crop) for wall-4.jpg so the head is never cropped
    t = None if dst == 'wall-4.jpg' else TARGET_RATIO
    maybe_process(os.path.join(UPLOADS, src), PHOTO(dst), max_w=max_w, q=84, target=t)

# childhood (already cropped to inner photo)
maybe_process(CHILD_ASSET, PHOTO('wall-child.jpg'), max_w=900, q=86, rotate90=False)

# memes
memes = [
    ('IMG-20260605-WA0041.jpg','meme-4.jpg', 'Arati, in full look ✨', 'Main character — always', 900, True, None),
    ('IMG_20260119_162539.jpg','meme-5.jpg', 'The moment Arati smiles', 'Absolute certified joy 😄', 860, False, 0.055),
    ('IMG_20251207_185926.jpg','meme-6.jpg', 'Arati, wearing the look', 'Full aura. Zero effort. 💕', 860, False, 0.05),
    ('Snapchat-2018602822.jpg','meme-1.jpg', 'Arati on her birthday', '100% status: celebration mode ❤️', 920, False, None),
    ('Snapchat-793871751.jpg', 'meme-2.jpg', 'Arati when she decides to be a cat 🐾', 'This is Arati', 860, False, None),
    ('Snapchat-2018721376.jpg','meme-3.jpg', 'Arati as', 'The CEO of this surprise 👑', 700, False, None),
]
for entry in memes:
    src, dst, top, bottom, max_w, feat = entry[:6]
    pc = entry[6] if len(entry) > 6 else None
    maybe_process(os.path.join(UPLOADS, src), PHOTO(dst), max_w=max_w, q=84, pre_crop_bottom=pc)

# groups (sideways -> rotate 90° CCW)
groups = [
    ('IMG-20260703-WA0016.jpg','crew-1.jpg', 'The us. Every time 💕', 700, -1.2),
    ('IMG-20260703-WA0047.jpg','crew-2.jpg', 'The crew 🎉',              700,  1.4),
]
for src, dst, caption, max_w, rot in groups:
    # crew photos are landscape after rotation — keep the full scene in frame
    maybe_process(os.path.join(UPLOADS, src), PHOTO(dst), max_w=max_w, q=84, rotate90=True, target=None)

# ---------- stickers ----------
stickers_html = ''
for name in ['gift', 'hat', 'heart', 'cake', 'trophy']:
    stickers_html += f'<img class="sticker" src="{sticker_uri(os.path.join(ASSETS, f"sticker-{name}.png"))}" alt="{name} sticker"/>'

# ---------- URIs ----------
def uri(name):
    return uri_of(PHOTO(name))

wall_html = ''
for (src, dst, caption, max_w, rot) in wall:
    extra_cls = ''
    if dst == 'wall-5.jpg':
        extra_cls = ' fillCard fillBlush'
    elif dst == 'wall-6.jpg':
        extra_cls = ' fillCard fillTiger'
    wall_html += f'''
      <button class="polaroid reveal{extra_cls}" data-cap="{caption}" style="transform:rotate({rot}deg)">
        <span class="strip"></span>
        <img loading="lazy" src="{uri(dst)}" alt="{caption}"/>
        <span class="cap">{caption}</span>
      </button>'''

meme_html = ''
for entry in memes:
    src, dst, top, bottom, max_w, feat = entry[:6]
    meme_html += f'''
      <button class="meme reveal{'' if not feat else ' feat'}" data-cap="{top}">
        <img loading="lazy" src="{uri(dst)}" alt="{top} — {bottom}"/>
        <span class="memeHeader">{top}</span>
        <span class="memeFoot">{bottom}</span>
      </button>'''

crew_html = ''
for src, dst, caption, max_w, rot in groups:
    crew_html += f'''
      <button class="crewPhoto reveal" data-cap="{caption}" style="transform:rotate({rot}deg)">
        <img loading="lazy" src="{uri(dst)}" alt="{caption}"/>
        <span class="cap">{caption}</span>
      </button>'''

child_uri = uri('wall-child.jpg')
hero_uri = uri('hero.jpg')

LETTER_HTML = '''
<p class="l1">Jinka 💕</p>
<p>Happy Birthday — and honestly, the best part of this day is that it's the most yours it's ever going to get.</p>
<p>Here's what I actually know about you (and it's a lot):</p>
<ul>
  <li>🕯️ You're famously “my favorite 🐯😍”. That snap is going straight on my wall. No argument.</li>
  <li>💅 Your “I don't care” energy is real — today it's 100% sovereign.</li>
  <li>🐾 You're un-put-down, unpredictable in the best way, and you make every room feel bigger.</li>
  <li>✨ Big personality. Bigger heart. 100% unstoppable.</li>
</ul>
<p>So here's the plan for today: make it loud, make it fun, talk to your people, laugh at your own stories — and be chaotic in the best way.</p>
<p>Love you. Forever.</p>
<p class="sig">HAPPY BIRTHDAY, JINKA!! ❤️</p>'''

CSS = r'''
:root{
  --bg:#150822; --bg2:#1f0d38; --pink:#ff4fa3; --pink2:#ff7ac8;
  --gold:#ffd166; --violet:#b18cff; --text:#fff; --cream:#fff6ea;
  --shadow:0 18px 50px rgba(0,0,0,.55);
}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--text);font-family:"Trebuchet MS","Segoe UI",system-ui,sans-serif;overflow-x:hidden}
body::before{
  content:"";position:fixed;inset:0;pointer-events:none;z-index:0;
  background:
    radial-gradient(1400px 800px at 10% -10%, rgba(255,79,163,.30), transparent 62%),
    radial-gradient(1100px 800px at 92% 6%,  rgba(177,140,255,.26), transparent 62%),
    radial-gradient(1500px 900px at 50% 116%, rgba(255,209,102,.16), transparent 64%),
    linear-gradient(180deg,#1d0b33 0%,#150822 44%,#1a0c2c 78%,#140a26 100%);
}
body::after{
  content:"";position:fixed;inset:0;pointer-events:none;z-index:2;opacity:.05;mix-blend-mode:overlay;
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='260' height='260'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.82' numOctaves='2' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='260' height='260' filter='url(%23n)' opacity='0.55'/%3E%3C/svg%3E");
}

/* aurora */
.bg{position:fixed;inset:0;z-index:0;pointer-events:none;overflow:hidden}
.blob{position:absolute;border-radius:50%;will-change:transform}
.b1{width:62vmax;height:62vmax;left:-18vmax;top:-22vmax;
  background:radial-gradient(circle, rgba(255,79,163,.34) 0%, rgba(255,79,163,0) 62%);animation:drift 26s ease-in-out infinite alternate}
.b2{width:56vmax;height:56vmax;right:-16vmax;top:-12vmax;
  background:radial-gradient(circle, rgba(177,140,255,.30) 0%, rgba(177,140,255,0) 62%);animation:drift 32s ease-in-out -6s infinite alternate-reverse}
.b3{width:70vmax;height:70vmax;left:50%;top:52vh;margin-left:-35vmax;
  background:radial-gradient(circle, rgba(255,209,102,.20) 0%, rgba(255,209,102,0) 62%);animation:drift 38s ease-in-out -12s infinite alternate}
.b4{width:46vmax;height:46vmax;right:-10vmax;bottom:-14vmax;
  background:radial-gradient(circle, rgba(125,255,212,.13) 0%, rgba(125,255,212,0) 60%);animation:drift 30s ease-in-out -4s infinite alternate-reverse}
@keyframes drift{0%{transform:translate(0,0) scale(1)}50%{transform:translate(4vmax,-3vmax) scale(1.09)}100%{transform:translate(-3vmax,4vmax) scale(.95)}}
#stars{position:absolute;inset:0}
.star{position:absolute;color:#ffd166;line-height:1;user-select:none;animation:twinkle var(--t,2.6s) ease-in-out infinite;opacity:0}
.star.heart{color:#ff7ac8}
@keyframes twinkle{0%,100%{opacity:0;transform:scale(.4) rotate(-12deg)}50%{opacity:1;transform:scale(1.15) rotate(10deg)}}
.wrap{position:relative;z-index:1}
button{cursor:pointer;color:inherit;font-family:inherit;background:none;border:none;padding:0;text-align:inherit;appearance:none}

/* progress */
#progress{position:fixed;top:0;left:0;height:4px;z-index:56;width:0;border-radius:0 4px 4px 0;
  background:linear-gradient(90deg,var(--pink),var(--gold),var(--violet));box-shadow:0 0 14px rgba(255,79,163,.75)}

/* mute */
#muteBtn{position:fixed;top:12px;right:12px;z-index:57;width:44px;height:44px;border-radius:50%;
  background:rgba(255,255,255,.12);border:1px solid rgba(255,209,102,.42);backdrop-filter:blur(8px);
  font-size:19px;display:flex;align-items:center;justify-content:center;transition:transform .25s,background .25s}
#muteBtn:hover{transform:scale(1.1);background:rgba(255,255,255,.22)}

/* gate */
#gate{position:fixed;inset:0;z-index:70;display:flex;align-items:center;justify-content:center;padding:20px;
  background:linear-gradient(180deg, rgba(24,10,44,.62) 0%, rgba(20,8,38,.70) 100%);
  backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px)}
#gateCard{width:min(370px,92vw);text-align:center;padding:34px 26px 30px;border-radius:26px;
  background:linear-gradient(160deg,#fffdf7 0%,#ffe9a8 60%,#ffd166 100%);color:#3a2411;
  box-shadow:0 30px 70px rgba(0,0,0,.6), 0 0 60px rgba(255,79,163,.22), inset 0 2px 0 #fffefb;
  transform:rotate(-2deg);animation:gateWobble 3.4s ease-in-out infinite;position:relative}
@keyframes gateWobble{0%,100%{transform:rotate(-2deg) translateY(0)}50%{transform:rotate(1.5deg) translateY(-10px)}}
#gateCard .ribbon{position:absolute;top:-16px;left:50%;transform:translateX(-50%) rotate(-3deg);
  background:linear-gradient(135deg,#ff4fa3,#b18cff);color:#fff;padding:7px 20px;border-radius:12px;
  font-weight:800;letter-spacing:2px;font-size:12px;box-shadow:0 8px 22px rgba(255,79,163,.5);white-space:nowrap}
#gateCard h2{font-size:26px;margin:18px 0 6px;font-family:Georgia,serif;line-height:1.25;color:#3a1c33}
#gateCard p{font-size:14px;line-height:1.5;color:#6b4a3a;margin:4px 0 18px}
#openBtn{cursor:pointer;border:0;border-radius:999px;padding:15px 28px;font-size:17px;font-weight:900;letter-spacing:.4px;
  color:#241028;background:linear-gradient(135deg,#ff4fa3 0%,#ff8ac1 50%,#ffd166 130%);
  box-shadow:0 12px 30px rgba(255,79,163,.55),0 2px 0 rgba(255,255,255,.65) inset;
  animation:btnpulse 1.8s ease-in-out infinite;transition:transform .15s ease}
#openBtn:hover{transform:scale(1.05)}
#openBtn:active{transform:scale(.97)}
@keyframes btnpulse{0%,100%{box-shadow:0 12px 30px rgba(255,79,163,.55),0 0 0 0 rgba(255,79,163,.35)}50%{box-shadow:0 12px 30px rgba(255,79,163,.55),0 0 0 18px rgba(255,79,163,0)}}
.floaty{position:absolute;pointer-events:none;animation:floaty 5s ease-in-out infinite;z-index:0}
@keyframes floaty{0%,100%{transform:translateY(0) rotate(-5deg)}50%{transform:translateY(-14px) rotate(5deg)}}

/* fx canvas + hearts */
#fxCanvas{position:fixed;inset:0;pointer-events:none;z-index:40}
.heartFloat{position:fixed;z-index:30;pointer-events:none;bottom:-40px;animation:heartUp linear forwards}
@keyframes heartUp{0%{transform:translateY(0) scale(.5);opacity:0}15%{opacity:.85}78%{opacity:.34}100%{transform:translateY(-105vh) scale(1.2);opacity:0}}

/* hero */
.hero{min-height:100vh;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;position:relative;padding:110px 18px 60px;overflow:hidden}
.hero::after{content:"";position:absolute;left:50%;top:52%;width:135vmin;height:135vmin;transform:translate(-50%,-50%);z-index:0;opacity:.35;pointer-events:none;
  background:conic-gradient(from 0deg, rgba(255,79,163,0) 0deg, rgba(255,79,163,.32) 42deg, rgba(255,209,102,0) 90deg, rgba(177,140,255,.30) 160deg, rgba(255,79,163,0) 205deg, rgba(125,255,212,.16) 250deg, rgba(255,209,102,0) 300deg, rgba(255,79,163,0) 360deg);
  border-radius:50%;filter:blur(46px);animation:heroRing 22s linear infinite}
@keyframes heroRing{0%{transform:translate(-50%,-50%) rotate(0deg)}100%{transform:translate(-50%,-50%) rotate(360deg)}}
.hero .badge{display:inline-flex;align-items:center;gap:8px;padding:8px 20px;border-radius:999px;font-weight:700;font-size:12px;
  color:var(--gold);background:linear-gradient(135deg,rgba(255,79,163,.25),rgba(177,140,255,.25));border:1px solid rgba(255,209,102,.55);letter-spacing:2px;z-index:1}
h1{font-family:Georgia,"Times New Roman",serif;font-weight:900;font-size:clamp(44px,11vw,84px);line-height:1.02;margin:22px 0 8px;z-index:1;
  background:linear-gradient(120deg,#fff 0%,var(--pink2) 30%,var(--gold) 65%,#fff 100%);background-size:220% auto;-webkit-background-clip:text;background-clip:text;color:transparent;
  animation:shimmer 4s linear infinite;filter:drop-shadow(0 0 26px rgba(255,79,163,.55))}
@keyframes shimmer{0%{background-position:0% 50%}100%{background-position:220% 50%}}
.herofa{display:flex;gap:12px;align-items:center;justify-content:center;z-index:1;position:relative}
.herofa::before{content:"";position:absolute;inset:-34% -10%;z-index:0;border-radius:50%;pointer-events:none;
  background:radial-gradient(ellipse at 50% 42%, rgba(255,209,102,.20), rgba(255,79,163,.07) 55%, transparent 72%);}
.herofa img{position:relative;z-index:1;width:clamp(150px,38vw,240px);border-radius:22px;box-shadow:0 24px 70px rgba(255,79,163,.55),0 0 70px rgba(255,209,102,.28);transform:rotate(-3.5deg);animation:floaty 5.5s ease-in-out infinite;cursor:zoom-in}
.herofa .heroPhotoBtn{position:relative;z-index:1;border-radius:22px;cursor:zoom-in}
.herofa .heroPhotoBtn:focus-visible{outline:2px solid var(--gold);outline-offset:6px}
.subtitle{margin-top:16px;font-family:Georgia,serif;font-weight:900;font-size:clamp(24px,8.5vw,40px);letter-spacing:2px;z-index:1;
  background:linear-gradient(120deg,#fff,var(--gold),#fff);background-size:220% auto;-webkit-background-clip:text;background-clip:text;color:transparent;animation:shimmer 3.5s linear infinite;filter:drop-shadow(0 0 20px rgba(255,209,102,.5))}
.tagline{margin-top:10px;color:#ffe9f3;font-size:clamp(14px,3.6vw,17px);letter-spacing:1px;z-index:1;text-shadow:0 0 18px rgba(255,79,163,.6)}
.sparkle{position:absolute;color:var(--gold);animation:sparkle 2.4s ease-in-out infinite;z-index:0;pointer-events:none}
@keyframes sparkle{0%,100%{opacity:.12;transform:scale(.7) rotate(0)}50%{opacity:1;transform:scale(1.25) rotate(20deg)}}

/* sections */
.section{max-width:1060px;margin:0 auto;padding:56px 22px 8px;position:relative;z-index:1}
.kicker{text-align:center;color:var(--violet);font-weight:700;letter-spacing:3px;font-size:12px;text-transform:uppercase;margin-bottom:10px}
.sectionTitle{text-align:center;font-family:Georgia,serif;font-size:clamp(26px,6vw,40px);margin:0 0 28px;line-height:1.2;text-shadow:0 0 34px rgba(255,79,163,.55)}
.reveal{opacity:0;transform:translateY(36px);transition:opacity .8s cubic-bezier(.2,.75,.25,1),transform .8s cubic-bezier(.2,.75,.25,1)}
.reveal.on{opacity:1;transform:none}

/* letter */
.letterWrap{position:relative;max-width:780px;margin:0 auto}
.letter{width:100%;margin:0;padding:clamp(28px,5vw,46px) clamp(28px,5vw,46px) 58px;border-radius:20px;color:#4a2b1a;
  background:linear-gradient(160deg,#fffdf6 0%,#fff6e6 62%,#ffe9bf 100%);
  box-shadow:0 30px 80px rgba(0,0,0,.5), inset 0 2px 0 #ffffff, inset 0 -30px 60px rgba(255,209,102,.28);
  font-family:"Segoe Script","Bradley Hand","Comic Sans MS",cursive;font-size:clamp(17px,4.4vw,19px);line-height:1.72;
  position:relative;text-align:left;cursor:pointer}
.letter::before{content:"";position:absolute;top:-18px;left:50%;transform:translateX(-50%);width:130px;height:34px;border-radius:8px;
  background:repeating-linear-gradient(45deg,#ffb3d1 0 14px,#ffd166 14px 28px);opacity:.95;box-shadow:0 6px 16px rgba(0,0,0,.3)}
.letter p{margin:0 0 14px;min-height:1.2em}
.letter ul{margin:4px 0 14px;padding-left:22px}
.letter li{margin:8px 0;min-height:1.3em}
.letter li::marker{color:var(--gold)}
.letter .l1{font-size:1.7em;color:#d6336c;font-weight:700}
.letter .sig{margin-top:20px;font-family:Georgia,serif;letter-spacing:1px;color:#3d1530;font-size:clamp(17px,5vw,22px);font-weight:800;
  text-shadow:0 0 18px rgba(255,79,163,.35)}
.typeSkip{text-align:center;font-size:12px;color:#9c7d5a;letter-spacing:1px;margin-top:6px;font-family:inherit;opacity:.8}
@keyframes fadeSwap{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}

/* wall */
.wallGrid{display:grid;grid-template-columns:repeat(2,1fr);gap:20px;align-items:start}
@media(min-width:640px){.wallGrid{grid-template-columns:repeat(3,1fr);gap:26px}}
.polaroid{display:flex;flex-direction:column;justify-content:space-between;width:100%;background:#fff;padding:12px 12px 0;border-radius:14px;position:relative;height:100%;
  box-shadow:0 16px 40px rgba(0,0,0,.45);transition:transform .45s cubic-bezier(.2,.75,.25,1),box-shadow .45s}
.polaroid:hover{transform:scale(1.045) rotate(0) !important;box-shadow:0 26px 60px rgba(255,79,163,.35)}
.polaroid img{display:block;width:100%;height:auto;max-width:100%;object-fit:contain;object-position:center center;background:var(--bg);border-radius:9px;box-shadow:0 0 0 3px #fff,0 0 0 5px rgba(255,79,163,.35);cursor:zoom-in}
.strip{position:absolute;top:-13px;left:50%;transform:translateX(-50%) rotate(-4deg);width:96px;height:24px;border-radius:3px;z-index:2;
  background:linear-gradient(45deg,rgba(255,79,163,.9) 0%,rgba(255,240,250,.85) 45%,rgba(177,140,255,.9) 100%);
  clip-path:polygon(4% 0,96% 0,98% 100%,2% 100%);opacity:.92;box-shadow:0 4px 10px rgba(0,0,0,.25)}
.polaroid .cap{display:block;flex-shrink:0;font-size:14px;font-weight:700;color:#4a2b1a;text-align:center;padding:12px 4px 14px;letter-spacing:.3px}
.polaroid.fillCard img{flex:1 1 auto;min-height:0;width:100%;height:100%;object-fit:cover}
.polaroid.fillBlush img{object-position:center 22%}
.polaroid.fillTiger img{object-position:center 18%}
.polaroid.childCard{grid-column:1/-1;max-width:460px;width:100%;margin:0 auto;padding:16px 16px 0}
.polaroid.childCard img{width:auto;height:auto;max-width:100%;max-height:68vh;margin:0 auto;object-fit:contain;object-position:center center}

/* memes */
.memeGrid{display:grid;grid-template-columns:1fr;gap:22px}
@media(min-width:640px){.memeGrid{grid-template-columns:1fr 1fr}
  .meme.feat{grid-column:1/-1;max-width:460px;margin:0 auto;width:100%}
}
.meme{border-radius:18px;overflow:hidden;background:#fff;box-shadow:var(--shadow);position:relative;transition:transform .4s}
.meme:nth-child(odd){transform:rotate(-1.2deg)}
.meme:nth-child(even){transform:rotate(1.4deg)}
.meme:hover{transform:rotate(0) scale(1.025);box-shadow:0 26px 60px rgba(255,209,102,.3)}
.meme img{display:block;width:100%;height:100%;object-fit:cover;max-height:440px;cursor:zoom-in}
.memeHeader{position:absolute;top:0;left:0;right:0;padding:9px 14px;text-align:center;font-weight:900;letter-spacing:.6px;font-size:clamp(12px,2.2vw,16px);
  color:#fff;background:linear-gradient(180deg,rgba(0,0,0,.78),rgba(0,0,0,.12));text-transform:uppercase;text-shadow:0 2px 6px #000;z-index:2}
.memeFoot{position:absolute;bottom:0;left:0;right:0;padding:9px 14px;text-align:center;font-weight:900;letter-spacing:.6px;font-size:clamp(12px,2.4vw,16px);
  color:#fff;background:linear-gradient(0deg,rgba(0,0,0,.82),rgba(0,0,0,.15));text-transform:uppercase;text-shadow:0 2px 6px #000;z-index:2}

/* crew */
.crewGrid{display:grid;grid-template-columns:1fr;gap:18px;align-items:start}
@media(min-width:620px){.crewGrid{grid-template-columns:1fr 1fr}}
.crewPhoto{display:block;background:#fff;border-radius:14px;overflow:hidden;box-shadow:0 16px 40px rgba(0,0,0,.4);padding:10px 10px 0;transition:transform .45s}
.crewPhoto:hover{transform:scale(1.03) rotate(0) !important}
.crewPhoto img{display:block;width:100%;max-height:420px;object-fit:cover;border-radius:10px;cursor:zoom-in}
.crewPhoto .cap{display:block;font-size:15px;font-weight:700;color:#4a2b1a;text-align:center;padding:12px 4px 14px}

/* badges */
.badges{display:grid;grid-template-columns:repeat(2,1fr);gap:16px;margin-top:4px}
@media(min-width:760px){.badges{grid-template-columns:repeat(4,1fr)}}
.badgeCard{text-align:center;padding:24px 12px;border-radius:22px;background:linear-gradient(160deg,#2b1140,#1c0c31);
  border:1px solid rgba(255,209,102,.3);box-shadow:0 18px 44px rgba(0,0,0,.45);position:relative;overflow:hidden;transition:transform .4s}
.badgeCard:hover{transform:translateY(-6px)}
.badgeCard .ic{font-size:42px;display:block;filter:drop-shadow(0 6px 14px rgba(255,209,102,.45))}
.badgeCard .t{margin:10px 0 4px;font-weight:800;font-size:16px;color:#ffe9a8;letter-spacing:.4px}
.badgeCard .d{font-size:12px;color:#cdb6ea;line-height:1.4}

/* finale */
.finale{position:relative;text-align:center;padding:70px 22px 56px}
.finale .glowHeart{font-size:clamp(58px,15vw,92px);line-height:1;cursor:pointer;display:inline-block;user-select:none;
  animation:heartBeat 1.35s ease-in-out infinite;filter:drop-shadow(0 0 26px rgba(255,79,163,.75))}
@keyframes heartBeat{0%,100%{transform:scale(1)}14%{transform:scale(1.28)}28%{transform:scale(1)}42%{transform:scale(1.22)}70%{transform:scale(1)}}
.finale .love{font-family:Georgia,serif;font-size:clamp(30px,8vw,46px);font-weight:900;margin:14px 0 6px;
  background:linear-gradient(120deg,#fff,var(--pink2),var(--gold),#fff);background-size:220% auto;-webkit-background-clip:text;background-clip:text;color:transparent;animation:shimmer 5s linear infinite}
.finale .hbig{font-size:clamp(15px,4vw,20px);color:#ffdfef;letter-spacing:3px;font-weight:700}
.stickerRow{display:flex;justify-content:center;gap:16px;margin-top:28px;flex-wrap:wrap}
.stickerRow img{width:clamp(74px,19vw,108px);border-radius:22px;box-shadow:0 14px 34px rgba(255,79,163,.4);transition:transform .35s;animation:floaty 5s ease-in-out infinite}
.stickerRow img:nth-child(even){animation-delay:1.4s}
.stickerRow img:nth-child(3){animation-delay:2.2s}
.stickerRow img:nth-child(4){animation-delay:.8s}
.stickerRow img:nth-child(5){animation-delay:1.9s}
.stickerRow img:hover{transform:scale(1.12) rotate(-6deg)}
.finale .foot{margin-top:24px;color:#b78ecf;font-size:12.5px;letter-spacing:1px}

.footerHeart{text-align:center;padding:26px 18px 48px;color:#e9d5ff;font-size:13px;letter-spacing:1px;opacity:.85}

/* lightbox */
#lb{position:fixed;inset:0;z-index:60;display:flex;align-items:center;justify-content:center;flex-direction:column;
  background:rgba(8,2,18,.9);backdrop-filter:blur(14px);opacity:0;pointer-events:none;transition:opacity .3s}
#lb.on{opacity:1;pointer-events:auto}
#lb img{max-height:76vh;max-width:86vw;border-radius:18px;box-shadow:0 40px 120px rgba(0,0,0,.6),0 0 60px rgba(255,79,163,.4);
  transform:scale(.9);transition:transform .35s cubic-bezier(.2,.8,.3,1.2)}
#lb.on img{transform:scale(1)}
#lbCap{margin-top:20px;font-family:Georgia,serif;font-size:clamp(17px,4.5vw,24px);text-shadow:0 0 30px rgba(255,79,163,.6);text-align:center;max-width:90vw}
#lbHint{position:absolute;bottom:22px;left:50%;transform:translateX(-50%);color:#c9abe0;font-size:12px;letter-spacing:2px;opacity:.75}

/* story mode */
.storyLaunch{display:flex;justify-content:center;margin:-10px 0 26px}
#storyBtn{display:inline-flex;align-items:center;gap:9px;border:0;border-radius:999px;padding:12px 24px;font-size:15px;font-weight:800;letter-spacing:.4px;
  color:#241028;background:linear-gradient(135deg,var(--gold),#ffb75e,#ff8ac1);box-shadow:0 12px 30px rgba(255,79,163,.35);transition:transform .2s,box-shadow .2s}
#storyBtn:hover{transform:scale(1.05);box-shadow:0 16px 36px rgba(255,79,163,.5)}
#storyBtn:active{transform:scale(.97)}
#story{position:fixed;inset:0;z-index:65;display:flex;flex-direction:column;align-items:center;justify-content:space-between;
  padding:max(14px,env(safe-area-inset-top)) 16px max(18px,env(safe-area-inset-bottom));
  background:rgba(10,3,20,.95);backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px);
  opacity:0;pointer-events:none;transition:opacity .3s ease;user-select:none}
#story.on{opacity:1;pointer-events:auto}
.storyTop{width:min(540px,100%);display:flex;flex-direction:column;gap:12px;z-index:3}
.storyBars{display:flex;gap:6px;width:100%}
.storyBar{flex:1;height:4px;border-radius:999px;background:rgba(255,255,255,.22);overflow:hidden}
.storyBarFill{height:100%;width:0%;border-radius:999px;background:linear-gradient(90deg,var(--pink),var(--gold))}
.storyHead{display:flex;align-items:center;justify-content:space-between;gap:12px}
.storyMeta{display:flex;align-items:center;gap:10px;font-size:13px;font-weight:700;letter-spacing:.8px;color:#f5dcff}
.storyCount{padding:4px 10px;border-radius:999px;background:rgba(255,255,255,.12);border:1px solid rgba(255,209,102,.35);color:var(--gold);font-size:12px}
.storyCtrls{display:flex;align-items:center;gap:8px}
.storyIconBtn{width:38px;height:38px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:16px;
  background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.22);color:#fff;transition:transform .18s,background .18s}
.storyIconBtn:hover{transform:scale(1.08);background:rgba(255,255,255,.22)}
.storyIconBtn:active{transform:scale(.94)}
.storyStage{position:relative;flex:1;width:min(760px,100%);display:flex;flex-direction:column;align-items:center;justify-content:center;
  min-height:0;padding:12px 0;touch-action:pan-y;overflow:hidden}
.storyFrame{position:relative;display:flex;align-items:center;justify-content:center;width:100%;height:100%;min-height:0;max-width:100%;max-height:100%}
#storyImg{display:block;width:auto;height:auto;max-height:100%;max-width:min(88vw,680px);border-radius:18px;
  object-fit:contain;object-position:center center;background:var(--bg);
  box-shadow:0 34px 100px rgba(0,0,0,.7),0 0 54px rgba(255,79,163,.35);
  transition:opacity .28s ease,transform .35s cubic-bezier(.2,.8,.3,1.2)}
#storyImg.swap{opacity:0;transform:scale(.95)}
.storyNav{position:absolute;top:50%;transform:translateY(-50%);z-index:4;width:44px;height:44px;border-radius:50%;
  display:flex;align-items:center;justify-content:center;font-size:26px;line-height:1;color:#fff;
  background:rgba(21,8,34,.58);border:1px solid rgba(255,255,255,.22);backdrop-filter:blur(6px);transition:transform .18s,background .18s}
.storyNav:hover{transform:translateY(-50%) scale(1.08);background:rgba(255,79,163,.35)}
.storyNav:active{transform:translateY(-50%) scale(.94)}
.storyNav.prev{left:6px}
.storyNav.next{right:6px}
.storyTap{position:absolute;top:0;bottom:0;width:30%;z-index:2;cursor:pointer}
.storyTap.left{left:0}
.storyTap.right{right:0}
.storyFoot{width:min(540px,100%);text-align:center;z-index:3;min-height:56px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px}
#storyCap{font-family:Georgia,serif;font-size:clamp(18px,4.5vw,25px);color:#fff;text-shadow:0 0 28px rgba(255,79,163,.65);line-height:1.35}
.storyHint{font-size:11.5px;color:#c9abe0;letter-spacing:1.4px;opacity:.75}
#storyEnd{display:none;flex-direction:column;align-items:center;justify-content:center;text-align:center;
  max-width:460px;padding:34px 26px;border-radius:26px;background:linear-gradient(165deg,rgba(43,17,64,.92),rgba(24,10,44,.95));
  border:1px solid rgba(255,209,102,.38);box-shadow:0 30px 90px rgba(0,0,0,.65),0 0 60px rgba(255,79,163,.22);animation:fadeSwap .45s ease}
#storyEnd.show{display:flex}
.storyEndIcon{font-size:56px;line-height:1;margin-bottom:16px;animation:heartBeat 1.35s ease-in-out infinite;filter:drop-shadow(0 0 22px rgba(255,79,163,.65))}
.storyEndQuote{font-family:Georgia,serif;font-size:clamp(20px,5vw,26px);line-height:1.45;color:var(--cream);margin:0 0 24px;text-shadow:0 0 24px rgba(255,79,163,.35)}
.storyEndBtns{display:flex;gap:12px;flex-wrap:wrap;justify-content:center}
.storyEndBtn{border:0;border-radius:999px;padding:12px 24px;font-size:15px;font-weight:800;letter-spacing:.4px;transition:transform .18s,box-shadow .18s}
.storyEndBtn.replay{color:#241028;background:linear-gradient(135deg,var(--gold),#ffb75e,#ff8ac1);box-shadow:0 10px 26px rgba(255,209,102,.35)}
.storyEndBtn.close{color:#fff;background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.28)}
.storyEndBtn:hover{transform:scale(1.05)}
.storyEndBtn:active{transform:scale(.96)}

/* hidden hearts challenge */
#heartCounter{position:fixed;top:12px;left:12px;z-index:57;display:inline-flex;align-items:center;gap:7px;
  padding:9px 14px;border-radius:999px;background:rgba(21,8,34,.74);border:1px solid rgba(255,209,102,.42);
  backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);color:var(--cream);font-size:13px;font-weight:800;
  letter-spacing:.3px;box-shadow:0 8px 24px rgba(0,0,0,.35);transition:transform .25s,border-color .25s,box-shadow .25s}
#heartCounter:hover{transform:scale(1.04);border-color:rgba(255,79,163,.7)}
#heartCounter:focus-visible{outline:2px solid var(--gold);outline-offset:3px}
#heartCounter .hcIcon{color:var(--pink);font-size:14px;line-height:1}
#heartCounter.done{border-color:rgba(255,209,102,.85);box-shadow:0 0 22px rgba(255,79,163,.35)}
#heartCounter.bump{animation:hcBump .45s cubic-bezier(.2,.8,.3,1.2)}
@keyframes hcBump{0%{transform:scale(1)}45%{transform:scale(1.12)}100%{transform:scale(1)}}
.hiddenHeart{position:absolute;z-index:25;width:44px;height:44px;border-radius:50%;display:flex;align-items:center;justify-content:center;
  pointer-events:auto;cursor:pointer;font-size:19px;line-height:1;color:var(--pink2);background:rgba(255,79,163,.14);border:1px solid rgba(255,209,102,.36);
  opacity:.68;transition:transform .25s ease,opacity .25s ease,color .25s ease,background .25s ease,box-shadow .25s ease}
.hiddenHeart:hover{opacity:1;transform:scale(1.18);color:var(--gold);background:rgba(255,79,163,.22);box-shadow:0 0 18px rgba(255,79,163,.45)}
.hiddenHeart:focus-visible{opacity:1;outline:2px solid var(--gold);outline-offset:3px}
.hiddenHeart.found{opacity:.95;color:var(--gold);background:rgba(255,209,102,.2);border-color:rgba(255,209,102,.75);
  box-shadow:0 0 18px rgba(255,209,102,.45);cursor:default;pointer-events:none}
.hiddenHeart.popAnim{animation:heartCollect .55s cubic-bezier(.2,.8,.3,1.2)}
@keyframes heartCollect{0%{transform:scale(1)}40%{transform:scale(1.48) rotate(-10deg)}100%{transform:scale(1) rotate(0)}}
.hhHero{right:clamp(16px,5vw,44px);bottom:24px}
.hhLetter{right:14px;bottom:12px;z-index:30;font-size:20px;color:#d6336c;background:rgba(255,79,163,.14);border-color:rgba(214,51,108,.35)}
.hhLetter.found{color:#b02458;background:rgba(255,79,163,.18);border-color:rgba(176,36,88,.48);box-shadow:0 0 14px rgba(214,51,108,.28)}
.hhWall{left:14px;top:56px}
.hhCrew{right:14px;top:56px}
.hhBadges{right:14px;bottom:-14px}
#secretCard{max-width:680px;margin:0 auto;padding:30px 24px;border-radius:24px;text-align:center;position:relative;
  background:linear-gradient(160deg,rgba(43,17,64,.88),rgba(24,10,44,.94));border:1px solid rgba(177,140,255,.35);
  box-shadow:0 24px 60px rgba(0,0,0,.45);transition:border-color .4s,box-shadow .4s,background .4s}
#secretCard.unlocked{border-color:rgba(255,209,102,.78);
  background:linear-gradient(160deg,rgba(66,22,86,.92),rgba(34,12,56,.96));
  box-shadow:0 26px 70px rgba(0,0,0,.5),0 0 48px rgba(255,79,163,.25)}
.secretIcon{font-size:44px;line-height:1;display:block;margin-bottom:10px;filter:drop-shadow(0 6px 16px rgba(255,79,163,.4))}
.secretTitle{font-family:Georgia,serif;font-size:clamp(22px,5vw,30px);margin:0 0 10px;color:var(--cream)}
.secretBadge{display:inline-block;padding:6px 16px;border-radius:999px;font-size:13px;font-weight:800;letter-spacing:.5px;margin-bottom:12px;
  color:#e9d5ff;background:rgba(177,140,255,.18);border:1px solid rgba(177,140,255,.4)}
#secretCard.unlocked .secretBadge{color:#241028;background:linear-gradient(135deg,var(--gold),#ff8ac1);border-color:transparent}
.secretDesc{margin:0 auto;max-width:440px;font-size:14.5px;line-height:1.55;color:#dbc7f5}
#openSecretBtn{display:none;margin:18px auto 0;border:0;border-radius:999px;padding:13px 26px;font-size:15px;font-weight:800;letter-spacing:.4px;
  color:#241028;background:linear-gradient(135deg,var(--gold),#ffb75e,#ff8ac1);box-shadow:0 12px 30px rgba(255,79,163,.35);transition:transform .2s,box-shadow .2s}
#openSecretBtn:hover{transform:scale(1.05);box-shadow:0 16px 36px rgba(255,79,163,.5)}
#openSecretBtn:active{transform:scale(.97)}
#secretCard.unlocked #openSecretBtn{display:inline-flex;align-items:center;gap:8px}
#secretLetterPaper{display:none;margin:22px auto 0;max-width:560px;padding:clamp(26px,5vw,40px);border-radius:18px;text-align:left;color:#4a2b1a;
  background:linear-gradient(160deg,#fffdf6 0%,#fff6e6 62%,#ffe9bf 100%);
  box-shadow:0 24px 60px rgba(0,0,0,.45),inset 0 2px 0 #ffffff,inset 0 -24px 50px rgba(255,209,102,.25);
  font-family:"Trebuchet MS","Segoe UI",system-ui,sans-serif;font-size:clamp(15.5px,3.9vw,17.5px);line-height:1.78;animation:fadeSwap .45s ease}
#secretLetterPaper.open{display:block}
#secretLetterPaper h3{font-family:Georgia,serif;font-size:clamp(20px,4.8vw,25px);color:#b02458;margin:0 0 18px;line-height:1.3;text-align:center}
#secretLetterPaper p{margin:0 0 15px}
#secretLetterPaper p:last-child{margin-bottom:0}
#secretLetterPaper .slGreeting{font-family:Georgia,serif;font-size:1.15em;font-weight:800;color:#d6336c}
#secretLetterPaper .slSig{margin-top:20px;font-family:Georgia,serif;font-weight:800;color:#3d1530}
@media(max-width:420px){
  #heartCounter{padding:7px 11px;font-size:12px;gap:5px}
  .hhWall{left:8px;top:48px}
  .hhCrew{right:8px;top:48px}
}

/* toast */
#toast{position:fixed;bottom:26px;left:50%;transform:translateX(-50%) translateY(24px);background:#fff;color:#241028;
  padding:12px 22px;border-radius:14px;font-weight:800;font-size:14px;z-index:80;opacity:0;transition:all .35s;box-shadow:0 18px 50px rgba(0,0,0,.5);max-width:88vw;text-align:center}
#toast.on{opacity:1;transform:translateX(-50%) translateY(0)}

@media(prefers-reduced-motion:reduce){
  *{animation-duration:.001s !important;animation-iteration-count:1 !important;transition-duration:.001s !important}
}
@media(max-width:640px){
  .wallGrid{grid-template-columns:repeat(2,1fr);gap:14px}
  .polaroid{padding:9px 9px 0;border-radius:12px;height:auto}
  .polaroid.fillCard img{flex:none;height:auto;width:100%;object-fit:contain}
  .polaroid .cap{font-size:12px;padding:9px 2px 11px}
  .crewGrid{grid-template-columns:1fr 1fr;gap:12px}
  .crewPhoto{padding:8px 8px 0}
  .crewPhoto .cap{font-size:12px;padding:9px 2px 11px}
  .badges{gap:12px}
  .finale .glowHeart{font-size:70px}
  #lbHint{bottom:16px}
}
@media(max-height:500px){
  #lb img{max-height:62vh}
  #lbCap{margin-top:10px;font-size:clamp(15px,3.5vw,20px)}
  #lbHint{bottom:8px}
  #storyEnd{padding:20px 22px;max-height:100%;overflow-y:auto}
}
'''

JS = r'''
(function(){
  var gate = document.getElementById('gate');
  var openBtn = document.getElementById('openBtn');
  var fx = document.getElementById('fxCanvas');
  var ctx = fx.getContext('2d');
  var pieces = [];
  var running = false;
  var DPR = window.devicePixelRatio || 1;
  var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function resize(){
    DPR = window.devicePixelRatio || 1;
    fx.width = Math.floor(window.innerWidth * DPR);
    fx.height = Math.floor(window.innerHeight * DPR);
    fx.style.width = window.innerWidth + 'px';
    fx.style.height = window.innerHeight + 'px';
  }
  resize(); window.addEventListener('resize', resize);

  var palette = ['#ff4fa3','#ffd166','#b18cff','#ffffff','#ff8ac1','#7dffd4'];
  function confetti(x, y, n){
    for (var i=0;i<n;i++){
      pieces.push({x:x,y:y,vx:(Math.random()-.5)*15,vy:-Math.random()*17-6,w:6+Math.random()*7,h:8+Math.random()*8,
        rot:Math.random()*Math.PI*2,vr:(Math.random()-.5)*.3,color:palette[Math.floor(Math.random()*palette.length)],
        life:1,shape:Math.random()<.3?'heart':'rect',size:9+Math.random()*11});
    }
    if(!running){running=true;requestAnimationFrame(tick);}
  }
  function drawHeart(px,py,s,c,rot){
    ctx.save(); ctx.translate(px,py); ctx.rotate(rot); ctx.fillStyle=c; ctx.beginPath();
    ctx.moveTo(0, s*0.32);
    ctx.bezierCurveTo(0,0,-s*0.85,-s*0.32,-s*0.5,-s*0.86);
    ctx.bezierCurveTo(-s*0.1,-s*1.18,0,-s*0.7,0,-s*0.42);
    ctx.bezierCurveTo(0,-s*0.7,s*0.1,-s*1.18,s*0.5,-s*0.86);
    ctx.bezierCurveTo(s*0.85,-s*0.32,0,0,0,s*0.32);
    ctx.fill(); ctx.restore();
  }
  function tick(){
    ctx.setTransform(DPR,0,0,DPR,0,0);
    ctx.clearRect(0,0,window.innerWidth,window.innerHeight);
    for(var i=pieces.length-1;i>=0;i--){
      var p=pieces[i];
      p.x+=p.vx; p.y+=p.vy; p.vy+=0.38; p.vx*=0.99; p.rot+=p.vr; p.life-=0.011;
      if(p.life<=0 || p.y>window.innerHeight+40){pieces.splice(i,1);continue;}
      ctx.save(); ctx.globalAlpha=Math.max(p.life,0);
      if(p.shape==='heart'){drawHeart(p.x,p.y,p.size,p.color,p.rot);}
      else{ctx.translate(p.x,p.y);ctx.rotate(p.rot);ctx.fillStyle=p.color;ctx.fillRect(-p.w/2,-p.h/2,p.w,p.h);}
      ctx.restore();
    }
    if(pieces.length){requestAnimationFrame(tick);}
    else{running=false;ctx.setTransform(DPR,0,0,DPR,0,0);ctx.clearRect(0,0,window.innerWidth,window.innerHeight);}
  }

  function spawnHearts(n){
    var emojis=['❤️','💗','✨','💕','⭐','💖'];
    for(var i=0;i<n;i++){
      var el=document.createElement('span');
      el.className='heartFloat';
      el.textContent=emojis[Math.floor(Math.random()*emojis.length)];
      el.style.left=(8+Math.random()*82)+'vw';
      el.style.fontSize=(16+Math.random()*32)+'px';
      var dur=3.6+Math.random()*3.4;
      el.style.animationDuration=dur+'s';
      el.style.animationDelay=(Math.random()*1.1)+'s';
      document.body.appendChild(el);
      setTimeout(function(){el.remove();},(dur+1.4)*1000);
    }
  }

  // ---------- audio jingle ----------
  var audioCtx = null, muted = false;
  function initAudio(){
    if(audioCtx) return;
    try{
      var AC = window.AudioContext || window.webkitAudioContext;
      audioCtx = new AC();
    }catch(e){ audioCtx = null; }
  }
  function beep(freq, delay, dur, type, vol){
    if(muted || !audioCtx) return;
    try{
      var osc = audioCtx.createOscillator(), g = audioCtx.createGain();
      osc.type = type || 'sine';
      osc.frequency.value = freq;
      var t = audioCtx.currentTime + delay;
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(vol || 0.09, t + 0.03);
      g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
      osc.connect(g); g.connect(audioCtx.destination);
      osc.start(t); osc.stop(t + dur + 0.05);
    }catch(e){}
  }
  function jingle(){
    if(muted || !audioCtx) return;
    beep(523.25, 0.00, 0.28, 'triangle', 0.085);   // C5
    beep(659.25, 0.12, 0.28, 'triangle', 0.085);   // E5
    beep(783.99, 0.24, 0.28, 'triangle', 0.085);   // G5
    beep(1046.50, 0.36, 0.42, 'triangle', 0.095);  // C6
    beep(1318.51, 0.50, 0.5, 'sine', 0.05);        // E6 shimmer
    beep(783.99, 0.46, 0.35, 'sine', 0.05);
  }
  function pop(){
    if(muted || !audioCtx) return;
    beep(1046.50, 0, 0.14, 'square', 0.05);
    beep(1318.51, 0.05, 0.14, 'sine', 0.045);
    beep(1567.98, 0.10, 0.2, 'sine', 0.04);
  }
  function heroBurst(){
    var r = document.querySelector('.hero').getBoundingClientRect();
    confetti(r.width/2, r.height*0.34, 110);
    spawnHearts(9);
  }

  if(openBtn){
    openBtn.addEventListener('click', function(){
      initAudio();
      var p = audioCtx && audioCtx.resume ? audioCtx.resume() : null;
      if(p && p.then) p.then(jingle);
      else jingle();
      gate.style.transition='opacity .6s ease, transform .6s ease';
      gate.style.opacity='0'; gate.style.transform='scale(1.07)';
      setTimeout(function(){ if(gate.parentNode) gate.parentNode.removeChild(gate); heroBurst(); },620);
    });
  }

  var muteBtn = document.getElementById('muteBtn');
  if(muteBtn){
    muteBtn.addEventListener('click', function(){
      muted = !muted;
      muteBtn.textContent = muted ? '🔇' : '🔊';
      muteBtn.setAttribute('aria-pressed', muted ? 'true' : 'false');
    });
  }

  // ---------- progress bar ----------
  var progress = document.getElementById('progress');
  function setProgress(){
    var h = document.documentElement;
    var max = h.scrollHeight - h.clientHeight;
    var pct = max > 0 ? (h.scrollTop || window.scrollY) / max : 0;
    progress.style.width = (pct * 100).toFixed(2) + '%';
  }
  window.addEventListener('scroll', setProgress, {passive:true});
  setProgress();

  // ---------- lightbox ----------
  var lb = document.getElementById('lb');
  var lbImg = document.getElementById('lbImg');
  var lbCap = document.getElementById('lbCap');
  var story = document.getElementById('story');
  var mainWrap = document.querySelector('main.wrap');
  var footerEl = document.querySelector('.footerHeart');
  var lastLbFocus = null;
  var lastStoryFocus = null;
  function syncScrollLock(){
    var lbOn = lb && lb.classList.contains('on');
    var storyOn = story && story.classList.contains('on');
    var modalOn = !!(lbOn || storyOn);
    document.body.style.overflow = modalOn ? 'hidden' : '';
    [mainWrap, footerEl, heartCounter, muteBtn].forEach(function(el){
      if(!el) return;
      if(modalOn) el.setAttribute('aria-hidden', 'true');
      else el.removeAttribute('aria-hidden');
      if('inert' in el) el.inert = modalOn;
    });
  }
  function closeLightbox(){
    if(!lb || !lb.classList.contains('on')) return;
    lb.classList.remove('on');
    syncScrollLock();
    if(lastLbFocus && lastLbFocus.focus) lastLbFocus.focus();
    lastLbFocus = null;
  }
  function openLightbox(src, cap){
    lastLbFocus = document.activeElement;
    lbImg.src = src;
    lbCap.textContent = cap || '';
    lb.classList.add('on');
    syncScrollLock();
    if(lb.focus) lb.focus();
  }
  document.querySelectorAll('.polaroid, .crewPhoto, .meme').forEach(function(card){
    card.addEventListener('click', function(){
      var img = card.querySelector('img');
      var capEl = card.querySelector('.cap') || card.querySelector('.memeFoot');
      openLightbox(img.src, capEl ? capEl.textContent : '');
    });
  });
  var heroPhotoBtn = document.querySelector('.heroPhotoBtn');
  if(heroPhotoBtn){
    heroPhotoBtn.addEventListener('click', function(e){
      e.stopPropagation();
      var img = heroPhotoBtn.querySelector('img');
      if(img) openLightbox(img.src, 'Jinka ✨');
    });
  }
  lb.addEventListener('click', closeLightbox);

  // ---------- memory story mode ----------
  var storyBtn = document.getElementById('storyBtn');
  var storyBars = document.getElementById('storyBars');
  var storyCount = document.getElementById('storyCount');
  var storyPause = document.getElementById('storyPause');
  var storyClose = document.getElementById('storyClose');
  var storyStage = document.getElementById('storyStage');
  var storyFrame = document.getElementById('storyFrame');
  var storyImg = document.getElementById('storyImg');
  var storyCap = document.getElementById('storyCap');
  var storyFoot = document.getElementById('storyFoot');
  var storyPrev = document.getElementById('storyPrev');
  var storyNext = document.getElementById('storyNext');
  var storyTapL = document.getElementById('storyTapL');
  var storyTapR = document.getElementById('storyTapR');
  var storyEnd = document.getElementById('storyEnd');
  var storyReplay = document.getElementById('storyReplay');
  var storyEndClose = document.getElementById('storyEndClose');

  var storySlides = Array.prototype.slice.call(document.querySelectorAll('.wallGrid .polaroid')).map(function(card){
    var img = card.querySelector('img');
    var capEl = card.querySelector('.cap');
    return {
      img: img,
      cap: capEl ? capEl.textContent : (card.getAttribute('data-cap') || '')
    };
  });
  var STORY_DUR = 4500;
  var storyIdx = 0, storyPaused = false, storyEndState = false;
  var storyElapsed = 0, storyLastTs = 0, storyRaf = null;
  var storyFills = [];

  if(storyBars && storySlides.length){
    storySlides.forEach(function(){
      var bar = document.createElement('div');
      bar.className = 'storyBar';
      var fill = document.createElement('div');
      fill.className = 'storyBarFill';
      bar.appendChild(fill);
      storyBars.appendChild(bar);
      storyFills.push(fill);
    });
  }

  function updateStoryBars(pct){
    for(var i=0;i<storyFills.length;i++){
      if(storyEndState || i < storyIdx) storyFills[i].style.width = '100%';
      else if(i === storyIdx) storyFills[i].style.width = Math.min(100, Math.max(0, pct)) + '%';
      else storyFills[i].style.width = '0%';
    }
  }
  function updatePauseUI(){
    if(!storyPause) return;
    storyPause.textContent = storyPaused ? '▶' : '⏸';
    storyPause.setAttribute('aria-label', storyPaused ? 'Resume story' : 'Pause story');
    storyPause.setAttribute('aria-pressed', storyPaused ? 'true' : 'false');
    storyPause.style.display = storyEndState ? 'none' : 'flex';
  }
  function showStoryEndScreen(){
    storyEndState = true;
    storyFrame.style.display = 'none';
    storyFoot.style.display = 'none';
    storyEnd.classList.add('show');
    if(storyCount) storyCount.textContent = storySlides.length + ' / ' + storySlides.length;
    updateStoryBars(100);
    updatePauseUI();
  }
  function renderStorySlide(idx){
    if(!storySlides.length) return;
    if(idx >= storySlides.length){ showStoryEndScreen(); return; }
    storyEndState = false;
    storyIdx = Math.max(0, idx);
    storyEnd.classList.remove('show');
    storyFrame.style.display = 'flex';
    storyFoot.style.display = 'flex';
    var item = storySlides[storyIdx];
    storyImg.classList.add('swap');
    storyImg.src = item.img ? (item.img.currentSrc || item.img.src) : '';
    storyImg.alt = item.img ? (item.img.alt || item.cap) : item.cap;
    requestAnimationFrame(function(){ storyImg.classList.remove('swap'); });
    storyCap.textContent = item.cap;
    if(storyCount) storyCount.textContent = (storyIdx + 1) + ' / ' + storySlides.length;
    storyElapsed = 0;
    storyLastTs = performance.now();
    updateStoryBars(0);
    updatePauseUI();
  }
  function storyTick(ts){
    if(!story || !story.classList.contains('on')) return;
    if(!storyPaused && !storyEndState){
      var dt = ts - storyLastTs;
      storyLastTs = ts;
      storyElapsed += dt;
      var pct = (storyElapsed / STORY_DUR) * 100;
      if(storyElapsed >= STORY_DUR){
        renderStorySlide(storyIdx + 1);
      } else {
        updateStoryBars(pct);
      }
    } else {
      storyLastTs = ts;
    }
    storyRaf = requestAnimationFrame(storyTick);
  }
  function openStory(startIdx){
    if(!story || !storySlides.length) return;
    if(lb && lb.classList.contains('on')) closeLightbox();
    lastStoryFocus = document.activeElement;
    storyPaused = false;
    story.classList.add('on');
    syncScrollLock();
    renderStorySlide(startIdx || 0);
    if(storyRaf) cancelAnimationFrame(storyRaf);
    storyLastTs = performance.now();
    storyRaf = requestAnimationFrame(storyTick);
    if(storyClose) storyClose.focus();
  }
  function closeStory(){
    if(!story || !story.classList.contains('on')) return;
    story.classList.remove('on');
    if(storyRaf){ cancelAnimationFrame(storyRaf); storyRaf = null; }
    syncScrollLock();
    if(lastStoryFocus && lastStoryFocus.focus) lastStoryFocus.focus();
    else if(storyBtn) storyBtn.focus();
    lastStoryFocus = null;
  }
  function nextStory(){
    if(storyEndState) return;
    renderStorySlide(storyIdx + 1);
  }
  function prevStory(){
    if(storyEndState){ renderStorySlide(storySlides.length - 1); return; }
    if(storyIdx > 0) renderStorySlide(storyIdx - 1);
    else renderStorySlide(0);
  }
  function toggleStoryPause(){
    if(storyEndState) return;
    storyPaused = !storyPaused;
    storyLastTs = performance.now();
    updatePauseUI();
  }

  if(storyBtn) storyBtn.addEventListener('click', function(){ openStory(0); });
  if(storyClose) storyClose.addEventListener('click', function(e){ e.stopPropagation(); closeStory(); });
  if(storyPause) storyPause.addEventListener('click', function(e){ e.stopPropagation(); toggleStoryPause(); });
  if(storyPrev) storyPrev.addEventListener('click', function(e){ e.stopPropagation(); prevStory(); });
  if(storyNext) storyNext.addEventListener('click', function(e){ e.stopPropagation(); nextStory(); });
  if(storyTapL) storyTapL.addEventListener('click', function(e){ e.stopPropagation(); prevStory(); });
  if(storyTapR) storyTapR.addEventListener('click', function(e){ e.stopPropagation(); nextStory(); });
  if(storyReplay) storyReplay.addEventListener('click', function(e){ e.stopPropagation(); storyPaused = false; renderStorySlide(0); });
  if(storyEndClose) storyEndClose.addEventListener('click', function(e){ e.stopPropagation(); closeStory(); });

  var touchStartX = 0, touchStartY = 0;
  if(storyStage){
    storyStage.addEventListener('touchstart', function(e){
      if(!e.touches || !e.touches.length) return;
      touchStartX = e.touches[0].clientX;
      touchStartY = e.touches[0].clientY;
    }, {passive:true});
    storyStage.addEventListener('touchend', function(e){
      if(!e.changedTouches || !e.changedTouches.length) return;
      var dx = e.changedTouches[0].clientX - touchStartX;
      var dy = e.changedTouches[0].clientY - touchStartY;
      if(Math.abs(dx) > 40 && Math.abs(dx) > Math.abs(dy) * 1.2){
        if(dx < 0) nextStory();
        else prevStory();
      }
    }, {passive:true});
  }

  function trapStoryFocus(e){
    var btns = Array.prototype.slice.call(story.querySelectorAll('button')).filter(function(b){
      return b.offsetParent !== null && !b.disabled;
    });
    if(!btns.length) return;
    var first = btns[0], last = btns[btns.length - 1];
    if(e.shiftKey && document.activeElement === first){
      e.preventDefault(); last.focus();
    } else if(!e.shiftKey && document.activeElement === last){
      e.preventDefault(); first.focus();
    } else if(btns.indexOf(document.activeElement) === -1){
      e.preventDefault(); first.focus();
    }
  }

  document.addEventListener('keydown', function(e){
    if(story && story.classList.contains('on')){
      if(e.key === 'Escape'){ closeStory(); }
      else if(e.key === 'ArrowRight'){ nextStory(); }
      else if(e.key === 'ArrowLeft'){ prevStory(); }
      else if(e.key === 'Tab'){ trapStoryFocus(e); }
      else if(e.key === ' '){
        if(document.activeElement && document.activeElement.tagName === 'BUTTON') return;
        e.preventDefault();
        toggleStoryPause();
      }
      return;
    }
    if(lb && lb.classList.contains('on')){
      if(e.key === 'Escape' || e.key === 'Enter' || e.key === ' '){
        e.preventDefault();
        closeLightbox();
      } else if(e.key === 'Tab'){
        e.preventDefault();
        if(lb.focus) lb.focus();
      }
    }
  });

  // ---------- typewriter ----------
  var letter=document.getElementById('letter');
  var skip=document.getElementById('typeSkip');
  var blocks=Array.prototype.slice.call(letter.querySelectorAll('p, li'));
  var originals=blocks.map(function(el){return el.textContent;});
  var idx=0, charI=0, current=null, interval=null, started=false;

  function restore(){
    if(interval){clearInterval(interval);interval=null;}
    blocks.forEach(function(el,i){el.textContent=originals[i];el.style.display='';});
    if(skip)skip.style.display='none';
  }
  blocks.forEach(function(el){el.textContent='';el.style.display='none';});

  function startTyping(){
    if(started)return; started=true;
    nextBlock();
  }
  function nextBlock(){
    if(idx>=blocks.length){ if(skip)skip.style.display='none'; return; }
    current=blocks[idx];
    current.style.display='';
    var chars=Array.from(originals[idx]);
    charI=0;
    interval=setInterval(function(){
      if(charI>=chars.length){
        clearInterval(interval); interval=null;
        idx++;
        setTimeout(nextBlock, 230);
        return;
      }
      current.textContent+=chars[charI++];
    }, 16);
  }

  var waiting=true;
  var letterObserver = new IntersectionObserver(function(entries){
    entries.forEach(function(e){
      if(e.isIntersecting && waiting){
        waiting=false;
        setTimeout(startTyping, 350);
        letterObserver.disconnect();
      }
    });
  },{threshold:0.15});
  letterObserver.observe(letter);
  letter.addEventListener('click', function(e){
    if(e.target && e.target.closest && e.target.closest('.hiddenHeart')) return;
    restore();
  });

  // ---------- reveal on scroll ----------
  var io=new IntersectionObserver(function(entries){
    entries.forEach(function(e){
      if(e.isIntersecting){e.target.classList.add('on');io.unobserve(e.target);}
    });
  },{threshold:0.14});
  document.querySelectorAll('.reveal').forEach(function(el){io.observe(el);});

  // ---------- finale burst ----------
  var heart=document.getElementById('finaleHeart');
  function burst(){
    var r=heart.getBoundingClientRect();
    confetti(r.left+r.width/2,r.top+r.height/2,140);
    spawnHearts(12);
    pop();
  }
  heart.addEventListener('click', burst);

  var finale=document.querySelector('.finale');
  var autoBurst=new IntersectionObserver(function(entries){
    entries.forEach(function(e){
      if(e.isIntersecting){
        var r=finale.getBoundingClientRect();
        confetti(window.innerWidth/2, r.height*0.28, 120);
        spawnHearts(9);
        autoBurst.disconnect();
      }
    });
  },{threshold:0.35});
  autoBurst.observe(finale);

  // ---------- toast ----------
  var toast=document.getElementById('toast');
  var toastTimer=null;
  function showToast(msg){
    if(!toast) return;
    toast.textContent=msg;
    toast.classList.add('on');
    if(toastTimer) clearTimeout(toastTimer);
    toastTimer=setTimeout(function(){ toast.classList.remove('on'); }, 2600);
  }

  // ---------- hidden hearts challenge ----------
  var VALID_HEARTS = ['h1', 'h2', 'h3', 'h4', 'h5'];
  var heartEls = Array.prototype.slice.call(document.querySelectorAll('.hiddenHeart'));
  var heartCounter = document.getElementById('heartCounter');
  var heartCounterText = document.getElementById('heartCounterText');
  var secretCard = document.getElementById('secretCard');
  var secretIcon = document.getElementById('secretIcon');
  var secretBadge = document.getElementById('secretBadge');
  var secretDesc = document.getElementById('secretDesc');
  var openSecretBtn = document.getElementById('openSecretBtn');
  var secretLetterPaper = document.getElementById('secretLetterPaper');

  function heartChime(){
    if(muted || !audioCtx) return;
    beep(880.00, 0.00, 0.14, 'sine', 0.07);
    beep(1174.66, 0.08, 0.22, 'triangle', 0.075);
  }
  var foundHearts = [];
  function syncHeartsUI(animate){
    var count = foundHearts.length;
    var unlocked = count >= VALID_HEARTS.length;
    if(heartCounterText) heartCounterText.textContent = 'Hearts Found: ' + count + '/5';
    if(heartCounter){
      heartCounter.classList.toggle('done', unlocked);
      if(animate){
        heartCounter.classList.remove('bump');
        void heartCounter.offsetWidth;
        heartCounter.classList.add('bump');
      }
    }
    heartEls.forEach(function(btn){
      var id = btn.getAttribute('data-heart');
      var isFound = foundHearts.indexOf(id) !== -1;
      btn.classList.toggle('found', isFound);
      btn.disabled = isFound;
      btn.setAttribute('aria-disabled', isFound ? 'true' : 'false');
      if(isFound) btn.setAttribute('aria-label', 'Hidden heart collected');
      else {
        btn.classList.remove('popAnim');
        btn.setAttribute('aria-label', 'Collect hidden heart ' + (id ? id.replace('h', '') : ''));
      }
    });
    if(secretCard){
      secretCard.classList.toggle('unlocked', unlocked);
      if(secretIcon) secretIcon.textContent = unlocked ? '💌' : '🔒';
      if(secretBadge) secretBadge.textContent = unlocked ? '✨ Unlocked — 5/5 Hearts Found' : '🔒 Locked — ' + count + '/5 Hearts Found';
      if(secretDesc) secretDesc.textContent = unlocked
        ? 'All 5 hidden hearts found! Tap below to read your Secret Birthday Letter.'
        : 'Find all 5 hidden hearts tucked around this page to unlock your secret letter.';
      if(!unlocked && secretLetterPaper){
        secretLetterPaper.classList.remove('open');
        secretLetterPaper.setAttribute('aria-hidden', 'true');
        if(openSecretBtn){
          openSecretBtn.textContent = '💌 Read Secret Letter';
          openSecretBtn.setAttribute('aria-expanded', 'false');
        }
      }
    }
  }
  if(openSecretBtn && secretLetterPaper){
    openSecretBtn.addEventListener('click', function(){
      if(foundHearts.length < VALID_HEARTS.length) return;
      var isOpen = secretLetterPaper.classList.toggle('open');
      secretLetterPaper.setAttribute('aria-hidden', isOpen ? 'false' : 'true');
      openSecretBtn.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
      openSecretBtn.textContent = isOpen ? '✨ Hide Secret Letter' : '💌 Read Secret Letter';
      if(isOpen){
        initAudio();
        var p = audioCtx && audioCtx.resume ? audioCtx.resume() : null;
        if(p && p.then) p.then(pop);
        else pop();
        requestAnimationFrame(function(){
          if(secretLetterPaper.scrollIntoView){
            secretLetterPaper.scrollIntoView({behavior: reduced ? 'auto' : 'smooth', block: 'nearest'});
          }
        });
      }
    });
  }
  function collectHiddenHeart(btn){
    if(!btn) return;
    var id = btn.getAttribute('data-heart');
    if(VALID_HEARTS.indexOf(id) === -1 || foundHearts.indexOf(id) !== -1) return;
    foundHearts.push(id);
    btn.classList.add('popAnim');
    syncHeartsUI(true);
    initAudio();
    var p = audioCtx && audioCtx.resume ? audioCtx.resume() : null;
    if(foundHearts.length >= VALID_HEARTS.length){
      if(p && p.then) p.then(jingle);
      else jingle();
      var r = btn.getBoundingClientRect();
      confetti(r.left + r.width/2, r.top + r.height/2, 90);
      spawnHearts(10);
      showToast('🎉 All 5 hearts found! Secret Birthday Letter unlocked!');
    } else {
      if(p && p.then) p.then(heartChime);
      else heartChime();
      showToast('💗 Hidden heart found! (' + foundHearts.length + '/5)');
    }
  }
  document.addEventListener('click', function(e){
    var btn = e.target && e.target.closest ? e.target.closest('.hiddenHeart') : null;
    if(!btn) return;
    e.stopPropagation();
    collectHiddenHeart(btn);
  }, true);
  if(heartCounter){
    heartCounter.addEventListener('click', function(){
      if(secretCard && secretCard.scrollIntoView){
        secretCard.scrollIntoView({behavior: reduced ? 'auto' : 'smooth', block: 'center'});
      }
      if(foundHearts.length < VALID_HEARTS.length){
        showToast('💗 ' + (VALID_HEARTS.length - foundHearts.length) + ' hidden heart(s) left to unlock the Secret Letter!');
      }
    });
  }
  syncHeartsUI(false);

  // ---------- background stars ----------
  var stars = document.getElementById('stars');
  if(stars && !reduced){
    var starCols = ['#ffd166','#ffd166','#fff','#ff9ac2','#c9b1ff'];
    var total = 46;
    for (var i=0;i<total;i++){
      var s = document.createElement('span');
      s.className = 'star';
      if (i % 9 === 0){ s.textContent = '♥'; s.classList.add('heart'); }
      else { s.textContent = '✦'; }
      s.style.left = Math.random()*100 + '%';
      s.style.top = Math.random()*100 + '%';
      s.style.fontSize = (7 + Math.random()*11) + 'px';
      s.style.color = starCols[Math.floor(Math.random()*starCols.length)];
      s.style.setProperty('--t', (2 + Math.random()*3) + 's');
      s.style.animationDelay = (Math.random()*4) + 's';
      s.style.opacity = '0';
      stars.appendChild(s);
    }
  }

  // ---------- hero sparkles ----------
  var hero=document.querySelector('.hero');
  var sparkleColors=['✨','⭐','🌟'];
  for(var i=0;i<14;i++){
    var s=document.createElement('span');
    s.className='sparkle';
    s.textContent=sparkleColors[Math.floor(Math.random()*sparkleColors.length)];
    s.style.left=Math.floor(Math.random()*96)+'vw';
    s.style.top=Math.floor(Math.random()*92)+'%';
    s.style.fontSize=(12+Math.random()*26)+'px';
    s.style.animationDelay=(Math.random()*2.4)+'s';
    s.style.animationDuration=(1.6+Math.random()*2.4)+'s';
    hero.appendChild(s);
  }
})();
'''

HTML = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"/>
<title>Happy Birthday, Jinka 🎉</title>
<meta name="description" content="A birthday surprise for Jinka"/>
<meta name="theme-color" content="#150822"/>
<style>{CSS}</style>
</head>
<body>
<div class="bg" aria-hidden="true">
  <span class="blob b1"></span>
  <span class="blob b2"></span>
  <span class="blob b3"></span>
  <span class="blob b4"></span>
  <div id="stars"></div>
</div>
<canvas id="fxCanvas"></canvas>
<div id="progress"></div>
<button id="heartCounter" type="button" aria-label="Hidden hearts progress">
  <span class="hcIcon" aria-hidden="true">♥</span>
  <span id="heartCounterText" aria-live="polite">Hearts Found: 0/5</span>
</button>
<button id="muteBtn" aria-label="Mute sound" title="Sound on/off">🔊</button>

<div id="gate" role="dialog" aria-label="Birthday surprise gate">
  <span class="floaty" style="left:10%;top:9%;font-size:36px">✨</span>
  <span class="floaty" style="right:10%;top:15%;font-size:30px;animation-delay:1.2s">💗</span>
  <span class="floaty" style="left:16%;bottom:12%;font-size:28px;animation-delay:.6s">⭐</span>
  <span class="floaty" style="right:15%;bottom:17%;font-size:36px;animation-delay:1.8s">🎉</span>
  <div id="gateCard">
    <span class="ribbon">📦 SECRET</span>
    <h2>Arati&rsquo;s<br/>Birthday Surprise</h2>
    <p>You have one surprise inside.<br/><strong>Nothing is revealed until you tap.</strong></p>
    <button id="openBtn">Open the surprise 🎁</button>
  </div>
</div>

<main class="wrap">
  <section class="hero">
    <span class="badge">🎂 A BIRTHDAY SURPRISE</span>
    <h1>Happy<br/>Birthday</h1>
    <div class="herofa"><button class="heroPhotoBtn" type="button" aria-label="View Arati — golden hour photo"><img src="{hero_uri}" alt="Arati — golden hour"/></button></div>
    <div class="subtitle">Jinka!!</div>
    <div class="tagline">hepliiiiiii ❤️ — the whole universe, on your birthday</div>
    <button class="hiddenHeart hhHero" type="button" data-heart="h1" aria-label="Collect hidden heart 1">♥</button>
  </section>

  <section class="section">
    <div class="kicker">💌 The letter</div>
    <h2 class="sectionTitle">To Jinka ✨</h2>
    <div class="letterWrap">
      <div class="letter reveal" id="letter">
        {LETTER_HTML}
        <div class="typeSkip" id="typeSkip">tap the letter to read faster →</div>
      </div>
      <button class="hiddenHeart hhLetter" type="button" data-heart="h2" aria-label="Collect hidden heart 2">♥</button>
    </div>
  </section>

  <section class="section">
    <div class="kicker">📸 Memory Wall</div>
    <h2 class="sectionTitle">Every moment you&rsquo;re timeless ✨</h2>
    <button class="hiddenHeart hhWall" type="button" data-heart="h3" aria-label="Collect hidden heart 3">♥</button>
    <div class="storyLaunch">
      <button id="storyBtn" type="button">✨ Play Memory Story</button>
    </div>
    <div class="wallGrid">
      <button class="polaroid childCard reveal" data-cap="Small Arati ✦ Big Arati" style="transform:rotate(-1.4deg)">
        <span class="strip"></span>
        <img loading="lazy" src="{child_uri}" alt="Small Arati — childhood photo"/>
        <span class="cap">Small Arati ✦ Big Arati</span>
      </button>
      {wall_html}
    </div>
  </section>

  <section class="section">
    <div class="kicker">😂 The Memes</div>
    <h2 class="sectionTitle">The official meme gallery 🔥</h2>
    <div class="memeGrid">{meme_html}</div>
  </section>

  <section class="section">
    <div class="kicker">💕 The Crew</div>
    <h2 class="sectionTitle">Us 🎊</h2>
    <button class="hiddenHeart hhCrew" type="button" data-heart="h4" aria-label="Collect hidden heart 4">♥</button>
    <div class="crewGrid">{crew_html}</div>
  </section>

  <section class="section">
    <div class="kicker">🏆 Badges of honor</div>
    <h2 class="sectionTitle">Your official badges ✨</h2>
    <div class="badges">
      <div class="badgeCard reveal"><span class="ic">🏆</span><div class="t">Best Friend</div><div class="d">The essential one — unskippable</div></div>
      <div class="badgeCard reveal"><span class="ic">🔥</span><div class="t">Certified Chaos</div><div class="d">Beautifully, beautifully unbothered</div></div>
      <div class="badgeCard reveal"><span class="ic">😂</span><div class="t">Legendary Laugh</div><div class="d">You make every room feel like an idea</div></div>
      <div class="badgeCard reveal"><span class="ic">✨</span><div class="t">Un-Put-Down</div><div class="d">Maximum main character energy</div></div>
    </div>
    <button class="hiddenHeart hhBadges" type="button" data-heart="h5" aria-label="Collect hidden heart 5">♥</button>
  </section>

  <section class="section" id="secretSection">
    <div class="kicker">🔐 Secret Unlock</div>
    <div id="secretCard" class="reveal">
      <span id="secretIcon" class="secretIcon" aria-hidden="true">🔒</span>
      <h2 class="secretTitle">Secret Birthday Letter</h2>
      <div id="secretBadge" class="secretBadge">🔒 Locked — 0/5 Hearts Found</div>
      <p id="secretDesc" class="secretDesc">Find all 5 hidden hearts tucked around this page to unlock your secret letter.</p>
      <button id="openSecretBtn" type="button" aria-expanded="false" aria-controls="secretLetterPaper">💌 Read Secret Letter</button>
      <div id="secretLetterPaper" aria-hidden="true">
        <h3>💌 A Little Note for You, Jinka ❤️</h3>
        <p class="slGreeting">Hey Jinka!</p>
        <p>I hope this little surprise made you smile. 😂❤️</p>
        <p>You&rsquo;re a wonderful friend, and I hope life brings you endless happiness, success, and beautiful memories.</p>
        <p>Never stop smiling, stay crazy, and keep being your lovely self!</p>
        <p><strong>Happy Birthday, Arati! 🎂❤️</strong></p>
        <p class="slSig">With lots of smiles and best wishes,<br/>Your friend ❤️</p>
      </div>
    </div>
  </section>

  <section class="section finale">
    <span class="glowHeart" id="finaleHeart" title="Tap for a burst ❤️">❤️</span>
    <div class="love">Love you, Jinka ❤️</div>
    <div class="hbig">HAPPY BIRTHDAY!! 🎂🎉</div>
    <div class="stickerRow">{stickers_html}</div>
    <div class="foot">• made with 💛 &amp; a whole lot of love by your bestie crew •</div>
  </section>
</main>

<footer class="footerHeart">Jinka&rsquo;s Birthday Surprise &nbsp;•&nbsp; tap the big heart to burst ❤️</footer>

<div id="lb" role="dialog" aria-modal="true" aria-label="Photo lightbox" tabindex="-1">
  <img id="lbImg" src="" alt=""/>
  <div id="lbCap"></div>
  <div id="lbHint">tap anywhere to close</div>
</div>
<div id="story" role="dialog" aria-modal="true" aria-label="Memory Story Mode">
  <div class="storyTop">
    <div id="storyBars" class="storyBars"></div>
    <div class="storyHead">
      <div class="storyMeta">
        <span>📸 Memory Story</span>
        <span id="storyCount" class="storyCount">1 / 7</span>
      </div>
      <div class="storyCtrls">
        <button id="storyPause" class="storyIconBtn" type="button" aria-label="Pause story" aria-pressed="false">⏸</button>
        <button id="storyClose" class="storyIconBtn" type="button" aria-label="Close story">✕</button>
      </div>
    </div>
  </div>
  <div id="storyStage" class="storyStage">
    <div id="storyFrame" class="storyFrame">
      <div id="storyTapL" class="storyTap left" aria-hidden="true"></div>
      <div id="storyTapR" class="storyTap right" aria-hidden="true"></div>
      <button id="storyPrev" class="storyNav prev" type="button" aria-label="Previous memory">&#8249;</button>
      <img id="storyImg" src="" alt=""/>
      <button id="storyNext" class="storyNav next" type="button" aria-label="Next memory">&#8250;</button>
    </div>
    <div id="storyEnd">
      <span class="storyEndIcon">❤️</span>
      <p class="storyEndQuote">Every picture holds a memory. Every memory holds a little piece of you. ❤️</p>
      <div class="storyEndBtns">
        <button id="storyReplay" class="storyEndBtn replay" type="button">↻ Replay</button>
        <button id="storyEndClose" class="storyEndBtn close" type="button">Close</button>
      </div>
    </div>
  </div>
  <div id="storyFoot" class="storyFoot">
    <div id="storyCap" aria-live="polite"></div>
    <div class="storyHint">swipe or use ‹ › • space to pause</div>
  </div>
</div>
<div id="toast"></div>

<script>{JS}</script>
</body>
</html>'''

with open(os.path.join(OUT_DIR, 'birthday.html'), 'w', encoding='utf-8') as f:
    f.write(HTML)

size = os.path.getsize(os.path.join(OUT_DIR, 'birthday.html'))
print('Written:', os.path.join(OUT_DIR, 'birthday.html'))
print('Size: %.2f MB' % (size / 1024 / 1024))
