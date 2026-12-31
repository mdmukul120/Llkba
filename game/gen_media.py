#!/usr/bin/env python3
"""Generate synthesized media assets: venue pictures (pic/), UI icons (ui/),
sound effects (snd/), bat textures (data/bat-*.webp)."""
import os, math, random, wave, struct
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

BASE = os.path.dirname(os.path.abspath(__file__))
PIC = os.path.join(BASE, 'pic'); SND = os.path.join(BASE, 'snd')
UI = os.path.join(BASE, 'ui'); DATA = os.path.join(BASE, 'data')
for d in (PIC, SND, UI, DATA): os.makedirs(d, exist_ok=True)

# ---------------- pictures ----------------
VEN = {
 'lane':  dict(sky=(158, 202, 234), sky2=(216, 234, 248), far=(122, 110, 94), g1=(182, 158, 112), g2=(148, 118, 82), pitch=(198, 174, 130), mode='lane'),
 'roof':  dict(sky=(146, 196, 240), sky2=(208, 232, 252), far=(102, 116, 140), g1=(172, 170, 166), g2=(142, 140, 136), pitch=(190, 178, 152), mode='roof'),
 'field': dict(sky=(156, 204, 238), sky2=(214, 234, 248), far=(84, 118, 68), g1=(108, 162, 78), g2=(74, 126, 52), pitch=(198, 178, 130), mode='field'),
 'paddy': dict(sky=(162, 208, 240), sky2=(220, 238, 250), far=(94, 130, 70), g1=(158, 176, 124), g2=(104, 138, 92), pitch=(182, 162, 118), mode='paddy'),
}
HOR = {'bat': .46, 'bowl': .42, 'win': .55, 'tin': .55, 'zoom': .62, 'fb': .50}
CX = {'bat': .52, 'bowl': .47, 'win': .40, 'tin': .60, 'zoom': .45, 'fb': .50,
      'f1': .30, 'f2': .70, 'f3': .50, 'f4': .32, 'f5': .28, 'f6': .68,
      'w1': .40, 'w2': .62, 'w3': .50, 'w4': .42, 'w5': .58, 'w6': .55}

def lerp_c(a, b, t): return tuple(int(a[i] + (b[i]-a[i])*t) for i in range(3))

def vgrad(W, H, top, bot):
    strip = Image.new('RGB', (1, H))
    px = strip.load()
    for y in range(H): px[0, y] = lerp_c(top, bot, y / max(1, H-1))
    return strip.resize((W, H))

def scene(venue, view, W, H, seed):
    P = VEN[venue]; rng = random.Random(seed)
    img = vgrad(W, H, P['sky'], P['sky2'])
    dr = ImageDraw.Draw(img, 'RGBA')
    hy = int(H * HOR.get(view, .50))
    # sun glow + clouds
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
    sx, sy = int(W*rng.uniform(.15, .85)), int(H*rng.uniform(.06, .2))
    od.ellipse([sx-90, sy-45, sx+90, sy+45], fill=(255, 250, 225, 150))
    for _ in range(7):
        cx, cy = rng.randrange(W), rng.randrange(max(10, hy//2))
        r = rng.randint(W//16, W//7)
        od.ellipse([cx-r, cy-r//4, cx+r, cy+r//4], fill=(255, 255, 255, 70))
    ov = ov.filter(ImageFilter.GaussianBlur(max(6, W//60)))
    img = Image.alpha_composite(img.convert('RGBA'), ov); dr = ImageDraw.Draw(img, 'RGBA')
    # far silhouette on horizon
    if P['mode'] in ('lane', 'roof'):
        x = -10
        while x < W:
            bw = rng.randint(W//14, W//5); bh = rng.randint(H//22, H//9)
            dr.rectangle([x, hy-bh, x+bw, hy+2], fill=P['far'] + (200,))
            x += bw + rng.randint(2, 14)
    else:
        x = 0
        while x < W:
            r = rng.randint(H//30, H//11)
            dr.ellipse([x-r, hy-r, x+r, hy+4], fill=P['far'] + (210,))
            x += int(r*1.4)
        for _ in range(6):
            x = rng.randrange(W)
            dr.line([x, hy, x, hy-H//16], fill=P['far'] + (200,), width=max(2, W//400))
    # ground
    gnd = vgrad(W, H-hy, P['g1'], P['g2'])
    img.paste(gnd, (0, hy)); dr = ImageDraw.Draw(img, 'RGBA')
    # ground streaks / mow bands
    for _ in range(26):
        y = rng.randrange(hy, H)
        dr.line([0, y, W, y + rng.randint(-6, 6)], fill=(255, 255, 255, rng.randint(8, 26)), width=rng.randint(1, 4))
    if P['mode'] == 'paddy':
        # water sheen bands
        yy = hy + 6
        for i in range(5):
            dr.rectangle([0, yy, W, yy+max(2, H//90)], fill=(230, 242, 250, 90))
            yy += int((H-hy) * (0.10 + i*0.035))
    if P['mode'] == 'field':
        # boundary rope arc
        dr.arc([-W*.1, hy-H*.02, W*1.1, hy+H*.16], 15, 165, fill=(240, 238, 220, 200), width=max(2, H//160))
    # pitch trapezoid
    cx = W * CX.get(view, .5)
    wt, wb = W*0.045, W*0.30
    pit = [(cx-wt/2, hy+3), (cx+wt/2, hy+3), (cx+wb/2, H), (cx-wb/2, H)]
    dr.polygon(pit, fill=P['pitch'] + (235,))
    dr.polygon([(cx-wt*0.22, hy+3), (cx+wt*0.22, hy+3), (cx+wb*0.22, H), (cx-wb*0.22, H)], fill=(255, 250, 235, 46))
    # creases
    for fy in (0.78, 0.97):
        y = hy + (H-hy)*fy; wHalf = (wb/2) * (0.3 + 0.7*fy)
        dr.line([cx-wHalf, y, cx+wHalf, y], fill=(250, 250, 248, 190), width=max(2, H//220))
    # stumps at far end
    for k in (-1, 0, 1):
        x = cx + k*wt*0.16
        dr.rectangle([x-2, hy+4, x+2, hy+H//38], fill=(80, 60, 30, 230))
    # venue sides
    if P['mode'] == 'lane':
        dr.polygon([(0, hy-2), (cx-wt*3.4, hy+2), (0, H)], fill=(146, 128, 100, 170))
        dr.polygon([(W, hy-2), (cx+wt*3.4, hy+2), (W, H)], fill=(134, 116, 90, 170))
        for _ in range(5):  # windows on left wall
            y = hy + rng.randint(H//16, H//3); s = rng.randint(H//26, H//13)
            x0 = rng.randint(4, W//22); x1 = x0 + s
            dr.rectangle([x0, y, x1, y+s//2], fill=(70, 60, 46, 160))
        for _ in range(4):  # tin shed right
            y = hy + rng.randint(H//14, H//3); s = rng.randint(H//20, H//10)
            x1 = W - rng.randint(W//20, W//9); x0 = x1 - s
            dr.rectangle([x0, y, x1, y+s//2], fill=(150, 90, 60, 150))
    elif P['mode'] == 'roof':
        dr.polygon([(0, H), (0, hy+int(H*.06)), (cx-wt*2.6, hy+2), (cx-wb*0.85, H)], fill=(150, 148, 144, 120))
        dr.polygon([(W, H), (W, hy+int(H*.06)), (cx+wt*2.6, hy+2), (cx+wb*0.85, H)], fill=(150, 148, 144, 120))
        # water tank silhouette right
        tx = int(W*.78)
        dr.rectangle([tx, hy-H//7, tx+W//11, hy+2], fill=(90, 86, 84, 200))
        dr.ellipse([tx, hy-H//7-H//60, tx+W//11, hy-H//7+H//26], fill=(100, 96, 94, 200))
    # grain dots
    for _ in range(W*H//26000):
        x, y = rng.randrange(W), rng.randrange(H)
        v = rng.randint(0, 255)
        dr.point((x, y), fill=(v, v, v, 26))
    img = img.convert('RGB')
    # vignette
    vig = Image.new('L', (W, H), 0); vd = ImageDraw.Draw(vig)
    vd.ellipse([-W*.3, -H*.3, W*1.3, H*1.3], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(max(20, W//14)))
    black = Image.new('RGB', (W, H), (8, 8, 10))
    img = Image.composite(img, black, vig)
    if W >= 1000: img = img.filter(ImageFilter.GaussianBlur(0.7))
    return img

def gen_pics():
    views = ['bat', 'bowl', 'win', 'tin', 'zoom', 'w1', 'w2', 'w3', 'w4', 'w5', 'w6', 'f1', 'f2', 'f3', 'f4', 'f5', 'f6', 'fb']
    count = 0
    for venue, pre in (('lane', ''), ('roof', 'roof-'), ('field', 'field-'), ('paddy', 'paddy-')):
        for view in views:
            lays = ['l'] if view[0] == 'f' else ['l', 'p']
            for lay in lays:
                for suf in ('', '-s'):
                    name = '%s%s-%s%s.webp' % (pre, view, lay, suf)
                    small = bool(suf)
                    if lay == 'l': W, H = (640, 360) if small else (1280, 720)
                    else: W, H = (360, 640) if small else (720, 1280)
                    img = scene(venue, view, W, H, hash(name) & 0xffffffff)
                    img.save(os.path.join(PIC, name), quality=82 if not small else 76)
                    count += 1
    # venue thumbnails + draw thumbs
    for venue in ('lane', 'roof', 'field', 'paddy'):
        scene(venue, 'bat', 480, 270, 1234).save(os.path.join(PIC, 't-%s.webp' % venue), quality=82); count += 1
    for bid, tint in (('plain', (198, 158, 96)), ('bexley', (186, 138, 84)), ('wexford', (210, 170, 110))):
        img = Image.new('RGB', (480, 270), tint); dr = ImageDraw.Draw(img)
        dr.rectangle([215, 40, 265, 150], fill=(90, 70, 50))
        dr.rounded_rectangle([205, 140, 275, 250], 14, fill=(228, 196, 140))
        img.save(os.path.join(PIC, 't-draw-%s.webp' % bid), quality=82); count += 1
    print('pics generated:', count)

# ---------------- sounds ----------------
SR = 22050
def write_wav(path, samples):
    frames = b''.join(struct.pack('<h', max(-32767, min(32767, int(s*32767)))) for s in samples)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(frames)

def tone(dur, f0, f1, amp, decay=3.0, harm=()):
    n = int(SR*dur); out = []; ph = 0.0
    for i in range(n):
        t = i/SR; f = f0 + (f1-f0)*(i/max(1, n-1))
        ph += 2*math.pi*f/SR
        v = math.sin(ph)
        for hf, ha in harm: v += ha * math.sin(ph*hf)
        out.append(v * amp * math.exp(-decay*t))
    return out

def noise(dur, amp, decay=2.0, lp=0.3, seed=1):
    rng = random.Random(seed); n = int(SR*dur); out = []; y = 0.0
    for i in range(n):
        t = i/SR
        x = rng.uniform(-1, 1)
        y += lp * (x - y)
        out.append(y * amp * math.exp(-decay*t) * 2.2)
    return out

def mix(*tracks):
    n = max(len(t) for t in tracks)
    out = [0.0]*n
    for t in tracks:
        for i, v in enumerate(t): out[i] += v
    m = max(1e-6, max(abs(x) for x in out))
    return [x/max(m, 0.95) for x in out]

def seq(parts):
    out = []
    for gap, part in parts:
        out += [0.0]*int(SR*gap) + part
    return out

def gen_sounds():
    S = {}
    S['crow'] = seq([(0, tone(.3, 720, 420, .5, 5, [(2.02, .4), (2.9, .18)])), (.12, tone(.35, 660, 380, .45, 5, [(2.02, .4)]))])
    S['bell'] = mix(tone(1.4, 1568, 1568, .35, 2.2, [(2.76, .5), (5.4, .22), (8.9, .1)]), tone(1.4, 2093, 2093, .12, 3))
    S['bird'] = seq([(0, tone(.09, 2400, 3300, .3, 4)), (.05, tone(.08, 2600, 3500, .28, 4)), (.05, tone(.12, 2200, 3100, .26, 4))])
    S['dog'] = seq([(0, mix(tone(.13, 320, 140, .6, 9, [(2.1, .5)]), noise(.13, .5, 10, .5, 3))), (.18, mix(tone(.13, 300, 130, .55, 9, [(2.1, .5)]), noise(.13, .45, 10, .5, 4)))])
    S['chop1'] = mix(noise(.16, .8, 14, .55, 5), tone(.16, 190, 90, .6, 12))
    S['chop3'] = mix(noise(.13, .85, 16, .65, 6), tone(.13, 240, 110, .55, 14))
    S['chop4'] = mix(noise(.2, .75, 11, .45, 7), tone(.2, 150, 70, .65, 10))
    S['chop5'] = mix(noise(.12, .9, 18, .7, 8), tone(.12, 300, 140, .5, 16))
    # crowd: loopable brown-noise swell
    rng = random.Random(9); n = int(SR*2.6); y = 0.0; cr = []
    for i in range(n):
        x = rng.uniform(-1, 1); y += 0.08*(x-y)
        env = 0.55 + 0.45*math.sin(2*math.pi*i/n)
        cr.append(y*2.6*env)
    S['crowd'] = cr
    S['clap'] = seq([(0, noise(.07, .8, 22, .6, 11)), (.07, noise(.07, .8, 22, .6, 12)), (.07, noise(.09, .85, 20, .6, 13)), (.08, noise(.1, .8, 18, .6, 14))])
    S['gasp0'] = noise(.32, .55, 3.2, .35, 15)
    S['gasp1'] = noise(.4, .6, 2.6, .3, 16)
    S['glass0'] = mix(tone(.5, 3200, 2900, .3, 7, [(1.5, .4), (2.3, .2)]), noise(.2, .3, 14, .8, 17))
    S['glass1'] = mix(tone(.5, 4100, 3800, .28, 7, [(1.4, .4)]), noise(.18, .28, 15, .8, 18))
    S['glass2'] = mix(tone(.6, 2700, 2400, .3, 6, [(1.6, .35), (2.5, .18)]), noise(.25, .3, 12, .8, 19))
    S['tinkle'] = seq([(0, tone(.3, 5200, 5000, .22, 9)), (.09, tone(.3, 4700, 4500, .2, 9)), (.09, tone(.35, 5600, 5400, .18, 9))])
    S['tin'] = mix(tone(.8, 840, 800, .3, 4, [(1.57, .6), (2.5, .4), (3.4, .25), (4.6, .14)]), noise(.25, .35, 12, .7, 20))
    S['catch'] = mix(noise(.1, .7, 16, .4, 21), tone(.12, 150, 80, .5, 12))
    S['brick'] = mix(noise(.2, .8, 9, .35, 22), tone(.22, 120, 60, .6, 8))
    S['wall'] = mix(noise(.18, .75, 10, .3, 23), tone(.2, 100, 55, .6, 8))
    S['step'] = noise(.07, .6, 20, .35, 24)
    S['tap'] = noise(.045, .55, 26, .7, 25)
    for name, samples in S.items():
        write_wav(os.path.join(SND, name + '.mp3'), samples)
    print('sounds generated:', len(S))

# ---------------- UI icons ----------------
def font(sz):
    try: return ImageFont.load_default(size=sz)
    except Exception:
        try: return ImageFont.load_default()
        except Exception: return None

def circle_icon(fname, fill, label, sub=None):
    img = Image.new('RGBA', (256, 256), (0, 0, 0, 0)); dr = ImageDraw.Draw(img)
    dr.ellipse([28, 28, 228, 228], fill=fill + (255,))
    dr.ellipse([44, 44, 212, 212], outline=(255, 255, 255, 90), width=5)
    f = font(118)
    tw = dr.textlength(label, font=f) if f else 0
    dr.text(((256-tw)/2, 62), label, fill=(255, 255, 255, 255), font=f)
    if sub: dr.text((232, 150), sub, fill=(255, 255, 255, 230), font=font(54))
    img.save(os.path.join(UI, fname))

def gen_ui():
    circle_icon('m-dot.webp', (112, 124, 146), '·')
    circle_icon('m-run.webp', (238, 138, 36), '1')
    circle_icon('m-four.webp', (44, 156, 64), '4')
    circle_icon('m-six.webp', (128, 66, 214), '6', '✦')
    circle_icon('m-out.webp', (214, 44, 38), 'W')
    circle_icon('m-wide.webp', (242, 166, 28), '½')
    # cups
    for rank, col in ((1, (214, 162, 34)), (2, (188, 190, 198)), (3, (178, 118, 66))):
        img = Image.new('RGBA', (256, 256), (0, 0, 0, 0)); dr = ImageDraw.Draw(img)
        dr.polygon([(58, 40), (198, 40), (182, 128), (74, 128)], fill=col + (255,))
        dr.chord([58, 40, 198, 92], 0, 180, fill=tuple(min(255, c+30) for c in col) + (255,))
        for sx in (58, 198):
            dr.arc([sx-38 if sx == 58 else sx, 52, sx+8 if sx == 58 else sx+38, 118], 90, 270, fill=col + (255,), width=10)
        dr.rectangle([118, 128, 138, 172], fill=col + (255,))
        dr.rectangle([88, 172, 168, 188], fill=col + (255,))
        dr.rectangle([72, 188, 184, 206], fill=tuple(max(0, c-40) for c in col) + (255,))
        f = font(62)
        dr.text((112, 66), str(rank), fill=(70, 50, 10, 255), font=f)
        img.save(os.path.join(UI, 'cup-%d.webp' % rank))
    # podium
    img = Image.new('RGBA', (256, 256), (0, 0, 0, 0)); dr = ImageDraw.Draw(img)
    dr.rectangle([28, 150, 96, 228], fill=(150, 156, 168, 255))
    dr.rectangle([96, 96, 160, 228], fill=(222, 172, 48, 255))
    dr.rectangle([160, 178, 228, 228], fill=(176, 118, 66, 255))
    dr.text((112, 120), '1', fill=(255, 255, 255, 255), font=font(52))
    img.save(os.path.join(UI, 'podium.webp'))
    # tape-red (tape roll strip)
    img = Image.new('RGBA', (256, 256), (0, 0, 0, 0)); dr = ImageDraw.Draw(img)
    dr.rounded_rectangle([26, 96, 230, 160], 12, fill=(198, 32, 40, 255))
    for x in range(40, 216, 22): dr.line([x, 100, x+10, 156], fill=(170, 24, 32, 255), width=5)
    dr.polygon([(230, 104), (252, 128), (230, 152)], fill=(198, 32, 40, 255))
    img.save(os.path.join(UI, 'tape-red.webp'))
    # bat icon
    img = Image.new('RGBA', (256, 256), (0, 0, 0, 0)); dr = ImageDraw.Draw(img)
    dr.rounded_rectangle([112, 18, 144, 96], 12, fill=(74, 58, 44, 255))
    for y in range(30, 92, 14): dr.line([114, y, 142, y], fill=(52, 40, 30, 255), width=4)
    dr.rounded_rectangle([88, 92, 168, 238], 26, fill=(206, 164, 102, 255))
    dr.rounded_rectangle([104, 108, 152, 222], 18, outline=(178, 134, 80, 255), width=6)
    img.save(os.path.join(UI, 'bat.webp'))
    # stick (stumps) icon
    img = Image.new('RGBA', (256, 256), (0, 0, 0, 0)); dr = ImageDraw.Draw(img)
    dr.ellipse([46, 206, 210, 232], fill=(0, 0, 0, 60))
    for x in (92, 120, 148):
        dr.rounded_rectangle([x, 66, x+16, 214], 7, fill=(242, 198, 60, 255))
    for x in (92, 120):
        dr.rounded_rectangle([x+6, 52, x+30, 64], 5, fill=(214, 170, 44, 255))
    img.save(os.path.join(UI, 'stick.webp'))
    print('ui icons done')

# ---------------- bat textures ----------------
def gen_bat_textures():
    for bid, tint in (('plain', (208, 168, 108)), ('bexley', (196, 146, 90)), ('wexford', (218, 178, 118))):
        img = vgrad(256, 512, tint, tuple(max(0, c-28) for c in tint))
        dr = ImageDraw.Draw(img, 'RGBA')
        dr.rectangle([0, 0, 256, 108], fill=(66, 52, 42, 255))       # handle grip
        for y in range(8, 104, 18): dr.line([0, y, 256, y+22], fill=(44, 34, 26, 255), width=6)
        dr.rectangle([70, 150, 186, 430], fill=(255, 244, 214, 120))  # sticker
        dr.rectangle([70, 150, 186, 190], fill=(170, 40, 40, 200))
        img.save(os.path.join(DATA, 'bat-%s.webp' % bid), quality=86)
    print('bat textures done')

if __name__ == '__main__':
    gen_pics(); gen_sounds(); gen_ui(); gen_bat_textures()
    print('gen_media done')
