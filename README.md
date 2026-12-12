# 🎂 Jinka's Birthday Surprise

A single, self-contained HTML file — no installs, no dependencies, works offline.

## What's inside
- **Click-to-reveal gate** — a wobbling mystery package on a frosted-glass layer over the live aurora background. Tap *Open the surprise 🎁* and a cheerful jingle + confetti + heart shower fires. A **🔊/🔇 mute toggle** sits in the top-right corner.
- **Hero** — shimmering gradient headline, golden-hour portrait with glowing halo, floating hearts and sparkles, full-screen decor animations.
- **Letter** — handwritten-style, typewriter-typed message. Tap to read faster.
- **❓ Truth or Fact (easter egg)** — an interactive 5-question Yes/No trivia game about Arati, built strictly from the real photos and memes on the page (no invented facts, no age). Yes/No → the answer + a little note reveal → continue. Progress hearts, a live ♥ score, a results card with confetti and a heart shower, and an **↻ Ask again** restart.
- **Memory Wall** — polaroid cards with tape strips, slight rotations, glowing hover and **lightbox zoom** (tap any photo to view it full-screen). The childhood passport photo is pre-cropped out of the dark screen and shown as a wider centerpiece.
- **Meme gallery** — her real photos with classic meme frames (top and bottom text bars) and lightbox zoom. Six frames: three brand-new ones (red-dress full-look feat card, close-up smile, floral look) plus the three originals (birthday, cat-filter, CEO). Phone-watermark edges are cropped out of the two new selfies.
- **The Crew** — the two group photos, rotated upright (they were sideways), kept full-scene with lightbox zoom.
- **Badges of honor** — Best Friend / Certified Chaos / Legendary Laugh / Un-Put-Down.
- **Finale** — tinted auto-confetti + heart burst on scroll, pulsating heart you can tap to burst again, a **📋 Copy link** button for sharing, sticker row, and a soft send-off.
- Plus a **scroll progress bar** at the top and a toast notification on copy.

Everything is self-contained inside `birthday.html` (≈2.3 MB, photos and stickers embedded as data URIs) — no external images, fonts, or CDN assets, so it can't break.

## Background (what makes it premium)
- **Aurora glow** — four large, soft, slowly drifting radial glows (pink / violet / gold / mint) — the page breathes, never freezes.
- **Twinkling starfield** — ~46 tiny twinkling sparkles + a few pink hearts scattered across the whole page (reduced-motion aware).
- **Film grain** — a very subtle SVG-noise overlay for that premium matte look.
- **Hero ring** — a slow-rotating conic-gradient glow behind the headline + a gold halo behind the portrait.
- **Frosted-glass gate** — the mystery card sits on a blurred layer so the aurora shows through around it.

## Photo editing (what was done)
Every photo is treated to one consistent look:
- **Orientation fixed** — the sideways group photos are rotated upright first.
- **Smart crop (4:5 portrait)** — face-aware crop so every photo keeps Arati (or the crew) in frame with headroom; the childhood passport photo is further straightened and zoomed out of the dark screen it was stored on.
- **Relight + grade** — brightness ~+5%, contrast +6%, saturation +13%, a warm gold tint, slight sharpen and a subtle vignette — so the photos all match the dark-violet neon theme (no washed-out or odd-looking shots).
- **Downscale** — max ~1000px, JPEG q≈84, to keep the single file light.

## File
- `birthday.html` — the surprise (open it in any browser, or attach it to email)
- `assets/` — the source sticker images (gift, hat, heart, cake, trophy)
- `build.py` — the generator script (re-run with `python3 build.py` to rebuild)

## How to share it as a link
The file works offline on its own. To get a shareable link:

1. **Netlify Drop (easiest)** — go to https://app.netlify.com/drop and drag `birthday.html` onto the page. You get a public link in seconds. Free.
2. **GitHub Pages** — push the file to a repo with Pages enabled; the link is permanent and free.
3. **Email it** — attach the file. The page opens locally in her mail client, no hosting needed.
4. **Google Drive / Drive link** — upload and share. Works, but the file stays in your account.

Send it at the perfect moment — a text like "quick, is this for you?" beats an email blast.

## Notes
- Photos were curated and compressed (max ~1000px, JPEG) to keep the page fast.
- The 570 joke was intentionally left out per your call. Layer it in later if you want — add a 4th meme card or a "hall of fame" badge with the exact punchline.
- To tweak anything (text, captions, photos) — edit the lists in `build.py` (`wall_photos`, `memes`, `groups`, `LETTER_HTML`) and re-run `python3 build.py`.
