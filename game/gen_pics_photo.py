#!/usr/bin/env python3
"""Build all pic/*.webp game backgrounds from photorealistic source plates
in srcimg/ (AI-generated per venue: A = bat-end view, B = bowler-end/reverse
view, C = detail/wall view; paddy B/C derived from A via flip/crops).
Different camera views are simulated with crops, zooms and flips."""
import os, random, zlib
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, 'srcimg')
PIC = os.path.join(BASE, 'pic')
os.makedirs(PIC, exist_ok=True)

VENUES = {
    'lane':  ('',       ['lane-a.jpg', 'lane-b.jpg', 'lane-c.jpg']),
    'roof':  ('roof-',  ['roof-a.jpg', 'roof-b.jpg', 'roof-c.jpg']),
    'field': ('field-', ['field-a.jpg', 'field-b.jpg', 'field-c.jpg']),
    # only paddy-a was generated (per-turn limit): B = flipped A, C = A (low crops)
    'paddy': ('paddy-', ['paddy-a.jpg', 'paddy-a.jpg', 'paddy-a.jpg']),
}

# view -> (base_idx, cx, cy, wfrac_land, wfrac_port, flip)
RECIPES = {
    'bat':  (0, .50, .55, .95, .34, False),
    'bowl': (1, .50, .55, .95, .34, False),
    'win':  (0, .20, .50, .78, .30, False),
    'tin':  (0, .80, .50, .78, .30, False),
    'zoom': (0, .50, .52, .52, .26, False),
    'fb':   (0, .50, .48, 1.0, .36, False),
    'w1':   (2, .28, .45, 1.0, .34, False),
    'w2':   (2, .72, .45, 1.0, .34, False),
    'w3':   (2, .50, .42, .68, .30, False),
    'w4':   (0, .10, .52, .58, .28, False),
    'w5':   (1, .90, .52, .58, .28, False),
    'w6':   (2, .50, .58, .85, .32, True),
    'f1':   (0, .30, .40, .90, .34, False),
    'f2':   (0, .70, .40, .90, .34, False),
    'f3':   (1, .32, .40, .90, .34, False),
    'f4':   (1, .68, .40, .90, .34, False),
    'f5':   (0, .50, .36, .72, .30, False),
    'f6':   (1, .50, .36, .72, .30, True),
}
# paddy C (detail) crops sit low in the frame (water close-up)
PADDY_C_CY = {'w1': .72, 'w2': .74, 'w3': .70, 'w6': .76}

def crop_to(img, cx, cy, wfrac, aspect):
    W, H = img.size
    cw = W * wfrac; ch = cw / aspect
    if ch > H: ch = H; cw = ch * aspect
    if cw > W: cw = W; ch = cw / aspect
    x0 = min(max(cx * W - cw / 2, 0), W - cw)
    y0 = min(max(cy * H - ch / 2, 0), H - ch)
    return img.crop((round(x0), round(y0), round(x0 + cw), round(y0 + ch)))

def finish(crop, target, name):
    rng = random.Random(zlib.crc32(name.encode()))
    img = crop
    img = ImageEnhance.Brightness(img).enhance(rng.uniform(.97, 1.03))
    img = ImageEnhance.Color(img).enhance(rng.uniform(1.0, 1.07))
    img = ImageEnhance.Contrast(img).enhance(rng.uniform(1.0, 1.05))
    if img.width < target[0]:        # upscale: soften, then sharpen lightly
        img = img.filter(ImageFilter.GaussianBlur(0.6))
    img = img.resize(target, Image.LANCZOS)
    img = img.filter(ImageFilter.UnsharpMask(radius=2, percent=65, threshold=2))
    return img

def save(img, fname, quality):
    img.save(os.path.join(PIC, fname), quality=quality)

def main():
    count = 0
    for venue, (pre, files) in VENUES.items():
        bases = []
        for i, f in enumerate(files):
            im = Image.open(os.path.join(SRC, f)).convert('RGB')
            if venue == 'paddy' and i == 1:
                im = ImageOps.mirror(im)
            bases.append(im)
        for view, (bi, cx, cy, wfL, wfP, flip) in RECIPES.items():
            if venue == 'paddy' and bi == 2 and view in PADDY_C_CY:
                cy = PADDY_C_CY[view]
            base = bases[bi]
            layouts = ['l'] if view[0] == 'f' else ['l', 'p']
            for lay in layouts:
                if lay == 'l':
                    wf, aspect, big, small = wfL, 1280/720, (1280, 720), (640, 360)
                else:
                    wf, aspect, big, small = wfP, 720/1280, (720, 1280), (360, 640)
                crop = crop_to(base, cx, cy, wf, aspect)
                if flip:
                    crop = ImageOps.mirror(crop)
                for suf, tgt, q in (('', big, 85), ('-s', small, 82)):
                    name = f'{pre}{view}-{lay}{suf}.webp'
                    save(finish(crop, tgt, name), name, q)
                    count += 1
        # venue thumbnail
        name = f't-{venue}.webp'
        save(finish(crop_to(bases[0], .5, .5, 1.0, 480/270), (480, 270), name), name, 84)
        count += 1
        print('venue done:', venue)
    print('photo pics generated:', count)

if __name__ == '__main__':
    main()
