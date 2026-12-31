#!/usr/bin/env python3
"""Generate synthesized game assets: character meshes (boys.bin/boys.txt),
atlas/normal textures, venue masks, bat meshes. Run from repo root or game/."""
import json, math, struct, gzip, base64, random, os, sys

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, 'data')
os.makedirs(DATA, exist_ok=True)

doc = json.load(open(os.path.join(DATA, 'boys.json'), encoding='utf-8'))
BIDX = {b: i for i, b in enumerate(doc['bones'])}

# ---------------- vector helpers ----------------
def sub(a, b): return (a[0]-b[0], a[1]-b[1], a[2]-b[2])
def add(a, b): return (a[0]+b[0], a[1]+b[1], a[2]+b[2])
def mul(a, s): return (a[0]*s, a[1]*s, a[2]*s)
def dot(a, b): return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
def cross(a, b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
def norm(a):
    l = math.sqrt(dot(a, a)) or 1.0
    return (a[0]/l, a[1]/l, a[2]/l)
def lrp(a, b, t): return (a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t, a[2]+(b[2]-a[2])*t)
def frame(d):
    a = (0, 1, 0) if abs(d[1]) < 0.9 else (1, 0, 0)
    u = norm(cross(d, a)); v = cross(d, u)
    return u, v
def sstep(x):
    x = max(0.0, min(1.0, x)); return x*x*(3-2*x)
def clampi(v, lo, hi): return max(lo, min(hi, int(round(v))))

# atlas uv rects (normalized, flipY=true): skin slot u0-.5 v.333-1 ; cloth u.5-1 v.333-1
UV_SKIN = (0.30, 0.38, 0.47, 0.58)
UV_CLOTH = (0.54, 0.38, 0.98, 0.95)
FX0, FX1 = 140/2048, 500/2048          # face rect u
FV0, FV1 = 1-570/1536, 1-150/1536      # face rect v (v1 = image top of rect)

class Mesh:
    def __init__(self):
        self.P = []; self.N = []; self.U = []; self.pid = []; self.ao = []
        self.SI = []; self.SW = []; self.T = []
    def vert(self, p, n, uv, pid, ao, weights):
        # weights: [(boneIndex, weight0-255), ...] -> pad/fix to 4, sum 255
        w = [[b, int(round(x))] for b, x in weights if x > 0]
        w.sort(key=lambda z: -z[1]); w = w[:4]
        while len(w) < 4: w.append([0, 0])
        tot = sum(x[1] for x in w)
        if tot <= 0: w[0][1] = 255; tot = 255
        w[0][1] += 255 - tot
        self.P.append(p); self.N.append(n); self.U.append(uv)
        self.pid.append(pid); self.ao.append(ao)
        self.SI.append(tuple(x[0] for x in w)); self.SW.append(tuple(x[1] for x in w))
        return len(self.P) - 1

def limb(M, A, B, r0, r1, bA, bB, pid, sides, rings, uvr, ex=1.0, ez=1.0,
         capA=True, capB=True, blend=(0.12, 0.88), ao=255):
    d = norm(sub(B, A)); u, v = frame(d)
    rows = []
    for i in range(rings + 1):
        t = i / rings
        C = lrp(A, B, t); rad = r0 + (r1 - r0) * t
        wB = sstep((t - blend[0]) / (blend[1] - blend[0])); wA = 1 - wB
        row = []
        for j in range(sides + 1):
            th = 2 * math.pi * j / sides
            co, si = math.cos(th), math.sin(th)
            p = add(C, add(mul(u, co * rad * ex), mul(v, si * rad * ez)))
            n = norm(add(mul(u, co / ex), mul(v, si / ez)))
            uv = (uvr[0] + (uvr[2]-uvr[0]) * (j / sides), uvr[1] + (uvr[3]-uvr[1]) * t)
            row.append(M.vert(p, n, uv, pid, ao, [(bA, 255*wA), (bB, 255*wB)]))
        rows.append(row)
    for i in range(rings):
        for j in range(sides):
            a, b, c, dd = rows[i][j], rows[i][j+1], rows[i+1][j], rows[i+1][j+1]
            M.T += [a, b, c, b, dd, c]
    if capA:
        ci = M.vert(A, mul(d, -1), ((uvr[0]+uvr[2])/2, uvr[1]), pid, ao, [(bA, 255)])
        for j in range(sides):
            M.T += [ci, rows[0][j+1], rows[0][j]]
    if capB:
        ci = M.vert(B, d, ((uvr[0]+uvr[2])/2, uvr[3]), pid, ao, [(bB, 255)])
        for j in range(sides):
            M.T += [ci, rows[-1][j], rows[-1][j+1]]

def box(M, C, ax, ay, az, hx, hy, hz, pid, uvr, boneFn):
    axes = [ax, ay, az]; half = [hx, hy, hz]
    # faces: (axis, sign, t1, t2) right-handed cyclic
    faces = [(0, 1, 1, 2), (0, -1, 2, 1), (1, 1, 2, 0), (1, -1, 0, 2), (2, 1, 0, 1), (2, -1, 1, 0)]
    for a, sg, t1, t2 in faces:
        n = mul(axes[a], sg)
        idx = []
        for (s1, s2) in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
            lc = [0, 0, 0]; lc[a] = sg; lc[t1] = s1; lc[t2] = s2
            p = C
            for k in range(3): p = add(p, mul(axes[k], lc[k] * half[k]))
            uv = (uvr[0] + (uvr[2]-uvr[0]) * (s1*0.5+0.5), uvr[1] + (uvr[3]-uvr[1]) * (s2*0.5+0.5))
            idx.append(M.vert(p, n, uv, pid, 255, boneFn(lc[0], lc[1], lc[2])))
        M.T += [idx[0], idx[1], idx[2], idx[0], idx[2], idx[3]]

def head_sphere(M, J, H, hi):
    latS = 10 if hi else 8; lonS = 14 if hi else 10
    C = add(J['head'], (0, (H - J['head'][1]) * 0.36, 0.008 * H))
    ry = (H - J['head'][1]) * 0.55; rx = ry * 0.84; rz = ry * 0.92
    rows = []
    for i in range(latS + 1):
        phi = -math.pi/2 + math.pi * i / latS
        row = []
        for j in range(lonS + 1):
            lam = 2 * math.pi * j / lonS
            dirv = (math.cos(phi)*math.sin(lam), math.sin(phi), math.cos(phi)*math.cos(lam))
            p = (C[0] + dirv[0]*rx, C[1] + dirv[1]*ry, C[2] + dirv[2]*rz)
            n = norm((dirv[0]/rx, dirv[1]/ry, dirv[2]/rz))
            uu = 0.5 + math.atan2(dirv[0], dirv[2]) / (2*math.pi)
            vv = (phi + math.pi/2) / math.pi
            uv = (FX0 + (FX1-FX0)*uu, FV0 + (FV1-FV0)*vv)
            pid = 3 if (dirv[1] > 0.28 or dirv[2] < -0.35) else 0
            ao = 205 if dirv[1] < -0.6 else 255
            row.append(M.vert(p, n, uv, pid, ao, [(BIDX['head'], 255)]))
        rows.append(row)
    for i in range(latS):
        for j in range(lonS):
            a, b, c, dd = rows[i][j], rows[i][j+1], rows[i+1][j], rows[i+1][j+1]
            M.T += [a, b, c, b, dd, c]

def build_body(J, H, hi):
    M = Mesh()
    sides = 12 if hi else 8; rings = 4 if hi else 3
    def B(name): return BIDX[name]
    hips, spine, chest, neck, head = J['hips'], J['spine'], J['chest'], J['neck'], J['head']
    # pelvis / shorts
    limb(M, add(hips, (0, -0.055*H, 0)), lrp(hips, spine, 0.75), 0.092*H, 0.090*H,
         B('hips'), B('spine'), 2, sides, rings, UV_CLOTH, ex=1.18, ez=0.84, blend=(0.1, 0.85))
    # shirt torso
    limb(M, lrp(hips, spine, 0.15), spine, 0.094*H, 0.098*H, B('hips'), B('spine'), 1,
         sides, rings, UV_CLOTH, ex=1.22, ez=0.82, capA=False, capB=False)
    limb(M, spine, chest, 0.100*H, 0.106*H, B('spine'), B('chest'), 1,
         sides, rings, UV_CLOTH, ex=1.24, ez=0.82, capA=False, capB=False)
    limb(M, chest, neck, 0.104*H, 0.086*H, B('chest'), B('neck'), 1,
         sides, rings, UV_CLOTH, ex=1.18, ez=0.80, capA=False, capB=False)
    # neck
    limb(M, neck, add(head, (0, -0.01*H, 0)), 0.040*H, 0.043*H, B('neck'), B('head'), 0,
         sides, rings, UV_SKIN, capA=False, capB=False, ao=225)
    head_sphere(M, J, H, hi)
    for S in ('L', 'R'):
        clav, uarm, farm, hand = J['clav'+S], J['uarm'+S], J['farm'+S], J['hand'+S]
        thigh, shin, foot, toe = J['thigh'+S], J['shin'+S], J['foot'+S], J['toe'+S]
        sgn = 1 if S == 'L' else -1
        limb(M, clav, uarm, 0.052*H, 0.047*H, B('clav'+S), B('uarm'+S), 1, sides, rings, UV_CLOTH)
        limb(M, uarm, lrp(uarm, farm, 0.45), 0.047*H, 0.043*H, B('uarm'+S), B('farm'+S), 1,
             sides, rings, UV_CLOTH, blend=(0.55, 0.98), capB=False)
        limb(M, lrp(uarm, farm, 0.40), farm, 0.042*H, 0.037*H, B('uarm'+S), B('farm'+S), 0,
             sides, rings, UV_SKIN, blend=(0.02, 0.5), capA=False)
        limb(M, farm, hand, 0.036*H, 0.029*H, B('farm'+S), B('hand'+S), 0,
             sides, rings, UV_SKIN, blend=(0.12, 0.88), capB=False)
        # hand box
        fbase = tuple(sum(J[k+S][i] for k in ('i1', 'm1', 'r1', 'l1'))/4 for i in range(3))
        ax_y = norm(sub(fbase, hand)) if dot(sub(fbase, hand), sub(fbase, hand)) > 1e-9 else norm((sgn*0.4, -0.8, 0.45))
        ax_x = norm(cross((0, 1, 0), ax_y)) if abs(ax_y[1]) < 0.95 else (1, 0, 0)
        ax_z = cross(ax_x, ax_y)
        C = add(hand, mul(ax_y, 0.045*H))
        box(M, C, ax_x, ax_y, ax_z, 0.030*H, 0.048*H, 0.014*H, 0, UV_SKIN,
            lambda x, y, z, S=S: [(B('hand'+S), 255)])
        # legs
        limb(M, thigh, lrp(thigh, shin, 0.55), 0.081*H, 0.067*H, B('thigh'+S), B('shin'+S), 2,
             sides, rings, UV_CLOTH, ex=1.08, ez=0.95, blend=(0.65, 1.0), capB=False)
        limb(M, lrp(thigh, shin, 0.48), shin, 0.065*H, 0.050*H, B('thigh'+S), B('shin'+S), 0,
             sides, rings, UV_SKIN, ex=1.05, ez=0.95, blend=(0.0, 0.4), capA=False)
        limb(M, shin, foot, 0.049*H, 0.035*H, B('shin'+S), B('foot'+S), 0,
             sides, rings, UV_SKIN, blend=(0.12, 0.88), capB=False)
        # shoe box
        D = norm(add(sub(toe, foot), (0, 0, 0.02)))
        ax_y = D
        ax_x = norm(cross((0, 1, 0), ax_y)) if abs(ax_y[1]) < 0.95 else (1, 0, 0)
        ax_z = cross(ax_x, ax_y)
        C = add(foot, add(mul(ax_y, 0.035*H), (0, 0.010*H, 0)))
        def shoeW(x, y, z, S=S):
            t = (y + 1) / 2
            return [(B('foot'+S), 255*(1-t)), (B('toe'+S), 255*t)]
        box(M, C, ax_x, ax_y, ax_z, 0.027*H, 0.055*H, 0.015*H, 5, UV_CLOTH, shoeW)
    return M

def align4(x): return (x + 3) & ~3

def pad_mesh(M, n, t):
    nv = len(M.P)
    i = 0
    while len(M.P) < n:
        k = i % nv; i += 1
        M.P.append(M.P[k]); M.N.append(M.N[k]); M.U.append(M.U[k])
        M.pid.append(M.pid[k]); M.ao.append(M.ao[k]); M.SI.append(M.SI[k]); M.SW.append(M.SW[k])
    while len(M.T) < t:
        M.T += [0, 0, 0]

def shape_arrays(M):
    pos = [(clampi(p[0]*1e4, -32767, 32767), clampi(p[1]*1e4, -32767, 32767), clampi(p[2]*1e4, -32767, 32767)) for p in M.P]
    nor = [(clampi(p[0]*127, -127, 127), clampi(p[1]*127, -127, 127), clampi(p[2]*127, -127, 127), 0) for p in M.N]
    uv = [(clampi(p[0]*65535, 0, 65535), clampi(p[1]*65535, 0, 65535)) for p in M.U]
    part = [(M.pid[i], M.ao[i], 0, 0) for i in range(len(M.P))]
    return pos, nor, uv, list(M.SI), list(M.SW), part, list(M.T)

def write_raw(buf, off, arrs):
    pos, nor, uv, si, sw, part, idx = arrs
    n = len(pos)
    struct.pack_into('<%dh' % (n*3), buf, off, *[x for p in pos for x in p])
    o = off + align4(n*6)
    struct.pack_into('<%db' % (n*4), buf, o, *[x for p in nor for x in p]); o += n*4
    struct.pack_into('<%dH' % (n*2), buf, o, *[x for p in uv for x in p]); o += n*4
    for arr in (si, sw, part):
        struct.pack_into('<%dB' % (n*4), buf, o, *[x for p in arr for x in p]); o += n*4
    struct.pack_into('<%dH' % len(idx), buf, o, *idx)
    return o + len(idx)*2

# ---- inverse of bundle Fm(): pack raw arrays into delta/planar format ----
def zz2(delta): return (delta*2 if delta >= 0 else -delta*2-1) & 0xFFFF

def pack_component(vals, mode):
    out = bytearray()
    if mode == 2:
        lows = bytearray(); highs = bytearray(); prev = 0
        for v in vals:
            d = (v - prev + 32768) % 65536 - 32768   # signed-16 representative; decode lands on v mod 65536
            z = zz2(d); prev = v
            lows.append(z & 255); highs.append((z >> 8) & 255)
        out += lows; out += highs
    elif mode == 1:
        prev = 0
        for v in vals:
            out.append((v - prev) & 255); prev = v
    else:
        out += bytes(vals)
    return bytes(out)

def pack_shape(arrs, n, t):
    pos, nor, uv, si, sw, part, idx = arrs
    specs = [(2, pos, 3), (1, nor, 4), (2, uv, 2), (0, si, 4), (0, sw, 4), (1, part, 4), (2, None, 3)]
    out = bytearray()
    for mode, arr, c in specs:
        if arr is not None:
            seqs = [[p[k] for p in arr] for k in range(c)]
        else:
            seqs = [[idx[i*3+k] for i in range(len(idx)//3)] for k in range(3)]
        for s in seqs:
            out += pack_component(s, mode)
    return bytes(out)

# ---------------- build all shapes ----------------
raw = bytearray(3841176)
packed_all = bytearray()
for sh in doc['shapes']:
    J = {k: tuple(v) for k, v in sh['joints'].items()}
    M = build_body(J, sh['height'], sh['lod'] == 'hi')
    pad_mesh(M, sh['n'], sh['t'])
    arrs = shape_arrays(M)
    end = write_raw(raw, sh['off'], arrs)
    packed_all += pack_shape(arrs, sh['n'], sh['t'])
    print('shape', sh['id'], sh['lod'], 'verts', sh['n'], 'tris<=', sh['t']//3, 'end ok:', end <= sh['off'] + align4(sh['n']*6) + sh['n']*20 + align4(sh['t']*2))
open(os.path.join(DATA, 'boys.bin'), 'wb').write(bytes(raw))
gz = gzip.compress(bytes(packed_all), compresslevel=9, mtime=0)
open(os.path.join(DATA, 'boys.txt'), 'w', encoding='utf-8').write(base64.b64encode(gz).decode() + '\n')
print('boys.bin', len(raw), 'packed', len(packed_all), 'gz', len(gz))

# ---------------- bat meshes (lo format) ----------------
def build_bat():
    M = Mesh()
    # blade box (per-face verts via box()) along -Y: handle top y=0.16 .. toe y=-0.40
    def boneW(x, y, z): return [(0, 255)]
    box(M, (0, -0.12, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), 0.054, 0.28, 0.019, 0, (0.1, 0.1, 0.9, 0.9), boneW)
    # handle cylinder along +Y
    limb(M, (0, 0.0, 0), (0, 0.17, 0), 0.016, 0.015, 0, 0, 0, 8, 1, (0.05, 0.02, 0.2, 0.2))
    return M

def write_bat(path_bin):
    M = build_bat()
    n = len(M.P); idx = M.T
    buf = bytearray()
    buf += struct.pack('>I', 0x42415431) + struct.pack('<I', n) + struct.pack('<I', len(idx))  # "BAT1"
    pos = [int(round(c*5e4)) for p in M.P for c in p]
    buf += struct.pack('<%dh' % (n*3), *pos)
    while len(buf) % 4: buf.append(0)
    flat = []
    for p in M.N: flat += [clampi(p[0]*127, -127, 127), clampi(p[1]*127, -127, 127), clampi(p[2]*127, -127, 127), 0]
    buf += struct.pack('<%db' % (n*4), *flat)
    uvf = []
    for p in M.U: uvf += [clampi(p[0]*65535, 0, 65535), clampi(p[1]*65535, 0, 65535)]
    buf += struct.pack('<%dH' % (n*2), *uvf)
    buf += struct.pack('<%dH' % len(idx), *idx)
    open(path_bin, 'wb').write(bytes(buf))
    print('bat bin', path_bin, n, 'verts', len(idx)//3, 'tris', len(buf), 'bytes')

for bid in ('plain', 'bexley', 'wexford'):
    write_bat(os.path.join(DATA, 'bat-%s.bin' % bid))

# ---------------- textures (atlas / normal / masks) ----------------
from PIL import Image, ImageDraw, ImageFilter
import random as _r

def noise_overlay(img, amt=6, seed=7):
    rng = _r.Random(seed)
    px = img.load(); W, H = img.size
    for _ in range(W*H//14):
        x = rng.randrange(W); y = rng.randrange(H)
        r, g, b = px[x, y][:3]
        d = rng.randint(-amt, amt)
        px[x, y] = (max(0, min(255, r+d)), max(0, min(255, g+d)), max(0, min(255, b+d)))
    return img

def make_atlas():
    img = Image.new('RGB', (2048, 1536), (248, 248, 248))
    dr = ImageDraw.Draw(img, 'RGBA')
    # skin slot [0,0,1024,1024]
    dr.rectangle([0, 0, 1024, 1024], fill=(158, 104, 68))
    # face rect
    FX, FY, FW, FH = 140, 150, 360, 420
    dr.rectangle([FX, FY, FX+FW, FY+FH], fill=(166, 112, 74))
    # hair (top ~40%)
    dr.rectangle([FX, FY, FX+FW, FY+168], fill=(36, 24, 14))
    for i in range(28):  # soften hairline
        a = int(120 * (1 - i/28))
        dr.line([FX, FY+158+i, FX+FW, FY+158+i], fill=(36, 24, 14, a))
    # ears shading
    dr.ellipse([FX-6, FY+210, FX+26, FY+300], fill=(150, 98, 62))
    dr.ellipse([FX+FW-26, FY+210, FX+FW+6, FY+300], fill=(150, 98, 62))
    # brows
    for cx in (FX+118, FX+242):
        dr.arc([cx-34, FY+196, cx+34, FY+232], start=200, end=340, fill=(34, 22, 12), width=9)
    # eyes
    for cx in (FX+118, FX+242):
        dr.ellipse([cx-17, FY+222, cx+17, FY+248], fill=(245, 240, 232))
        dr.ellipse([cx-8, FY+228, cx+8, FY+246], fill=(28, 18, 10))
        dr.ellipse([cx-3, FY+230, cx+3, FY+236], fill=(255, 255, 255))
    # nose shading
    dr.line([FX+180, FY+258, FX+172, FY+292], fill=(140, 90, 56), width=6)
    dr.ellipse([FX+158, FY+288, FX+202, FY+306], fill=(146, 94, 58))
    # mouth
    dr.ellipse([FX+142, FY+330, FX+218, FY+354], fill=(110, 58, 46))
    dr.ellipse([FX+152, FY+344, FX+208, FY+354], fill=(150, 84, 66))
    # cloth slot subtle weave shading
    for x in range(1024, 2048, 64):
        dr.line([x, 0, x, 1024], fill=(232, 232, 232), width=8)
    # eye slot
    dr.rectangle([1536, 1024, 2048, 1536], fill=(250, 250, 250))
    dr.ellipse([1662, 1150, 1922, 1410], fill=(96, 64, 32))
    dr.ellipse([1742, 1230, 1842, 1330], fill=(12, 8, 6))
    dr.ellipse([1770, 1246, 1798, 1274], fill=(255, 255, 255))
    img = noise_overlay(img, 5, 11)
    img.save(os.path.join(DATA, 'atlas.webp'), quality=88)
    img.resize((1024, 768)).save(os.path.join(DATA, 'atlas-s.webp'), quality=85)
    print('atlas done')

def make_normal():
    Image.new('RGB', (512, 512), (128, 128, 255)).save(os.path.join(DATA, 'normal.webp'), quality=90)
    print('normal done')

def make_mask(fname, base, seed):
    rng = _r.Random(seed)
    img = Image.new('RGB', (512, 512), base)
    ov = Image.new('RGBA', (512, 512), (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    for _ in range(46):
        x, y = rng.randrange(512), rng.randrange(512)
        r = rng.randint(40, 150)
        tone = rng.randint(185, 225)
        dr.ellipse([x-r, y-r//2, x+r, y+r//2], fill=(tone, tone, tone, 110))
    ov = ov.filter(ImageFilter.GaussianBlur(18))
    img = Image.alpha_composite(img.convert('RGBA'), ov).convert('RGB')
    img = noise_overlay(img, 3, seed)
    img.save(os.path.join(DATA, fname))
    print('mask', fname)

make_atlas(); make_normal()
make_mask('mask.png', (246, 240, 230), 3)
make_mask('mask-roof.png', (240, 240, 242), 5)
make_mask('mask-field.png', (238, 242, 230), 7)
make_mask('mask-paddy.png', (240, 242, 228), 9)
print('gen_assets done')
