"""Small numpy z-buffer renderer (orthographic, flat shaded, 2x supersampled)."""
import numpy as np, os, sys
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build import build, P
IMG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "images")

def cam(az, el):
    az, el = np.radians(az), np.radians(el)
    f = np.array([np.cos(el)*np.cos(az), np.cos(el)*np.sin(az), np.sin(el)])      # toward the camera
    r = np.cross([0,0,1], f); r /= np.linalg.norm(r)
    u = np.cross(f, r)
    return r, u, f

def render(items, az=-35, el=25, W=1700, H=1050, ss=2, center=None, scale=None, bg=((250,250,252),(228,231,238)), light=(-0.4,-0.6,0.8), title=None, labels=()):
    r, u, f = cam(az, el)
    allt = np.concatenate([t for t, c in items])
    pts = allt.reshape(-1,3)
    if center is None: center = (pts.min(0)+pts.max(0))/2
    xs = (pts-center)@r; ys = (pts-center)@u
    if scale is None:
        scale = 0.92*min(W/(xs.max()-xs.min()), H/(ys.max()-ys.min()))
    w, h = W*ss, H*ss; s = scale*ss
    zb = np.full((h, w), -1e9); img = np.zeros((h, w, 3))
    # gradient background
    g = np.linspace(0, 1, h)[:, None, None]
    img[:] = np.array(bg[0])[None,None,:]*(1-g) + np.array(bg[1])[None,None,:]*g
    L = np.array(light, float); L /= np.linalg.norm(L)
    for tris, col in items:
        col = np.array(col)*255
        n = np.cross(tris[:,1]-tris[:,0], tris[:,2]-tris[:,0]); ln = np.linalg.norm(n, axis=1, keepdims=True); ln[ln==0] = 1; n /= ln
        lam = np.clip(n@L, 0, 1)*0.55 + 0.45*np.clip(n@f, 0, 1)*0.5 + 0.30
        facing = n@f
        P2 = np.stack([((tris-center)@r)*s + w/2, h/2 - ((tris-center)@u)*s, (tris-center)@f], axis=-1)
        for k in range(len(tris)):
            if facing[k] <= -0.02: continue
            a, b, c = P2[k]
            x0 = int(max(0, np.floor(min(a[0],b[0],c[0])))); x1 = int(min(w-1, np.ceil(max(a[0],b[0],c[0]))))
            y0 = int(max(0, np.floor(min(a[1],b[1],c[1])))); y1 = int(min(h-1, np.ceil(max(a[1],b[1],c[1]))))
            if x1 < x0 or y1 < y0: continue
            den = (b[1]-c[1])*(a[0]-c[0]) + (c[0]-b[0])*(a[1]-c[1])
            if abs(den) < 1e-12: continue
            X, Y = np.meshgrid(np.arange(x0, x1+1)+0.5, np.arange(y0, y1+1)+0.5)
            l1 = ((b[1]-c[1])*(X-c[0]) + (c[0]-b[0])*(Y-c[1]))/den
            l2 = ((c[1]-a[1])*(X-c[0]) + (a[0]-c[0])*(Y-c[1]))/den
            l3 = 1-l1-l2
            m = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
            if not m.any(): continue
            Z = l1*a[2] + l2*b[2] + l3*c[2]
            sub = zb[y0:y1+1, x0:x1+1]
            upd = m & (Z > sub)
            sub[upd] = Z[upd]
            img[y0:y1+1, x0:x1+1][upd] = np.clip(col*lam[k], 0, 255)
    # crude edge darkening from depth discontinuities
    d = zb.copy(); d[d < -1e8] = np.nan
    gy = np.abs(np.diff(d, axis=0, prepend=d[:1])); gx = np.abs(np.diff(d, axis=1, prepend=d[:, :1]))
    edge = (np.nan_to_num(gx) + np.nan_to_num(gy)) > 1.2*ss
    img[edge] *= 0.55
    out = Image.fromarray(img.astype(np.uint8)).resize((W, H), Image.LANCZOS)
    if title or labels:
        dr = ImageDraw.Draw(out)
        try: fnt = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 26); fs = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 21)
        except Exception: fnt = fs = ImageFont.load_default()
        if title: dr.text((28, 22), title, fill=(30,34,44), font=fnt)
        for (pos3, text, off) in labels:
            q = (np.array(pos3)-center); px = W/2 + (q@r)*scale; py = H/2 - (q@u)*scale
            tx, ty = px+off[0], py+off[1]
            dr.line([(px, py), (tx, ty)], fill=(40,40,50), width=2); dr.ellipse([px-4, py-4, px+4, py+4], fill=(40,40,50))
            bb = dr.textbbox((tx, ty), text, font=fs); dr.rectangle([bb[0]-6, bb[1]-3, bb[2]+6, bb[3]+3], fill=(255,255,255), outline=(40,40,50))
            dr.text((tx, ty), text, fill=(20,20,30), font=fs)
    return out

def items_from(parts, names, offsets=None):
    out = []
    for n in names:
        t = np.concatenate(parts[n]['shells'])
        if offsets and n in offsets: t = t + np.array(offsets[n], float)
        out.append((t, parts[n]['color']))
    return out

if __name__ == '__main__':
    os.makedirs(IMG, exist_ok=True)
    parts = build()
    main = ['base_plate','machine_plate','motor_cradle_body','motor_cradle_cap','bo_motor_bare','rotor','brake_post','brake_pad','hardware','puck_proxy','strap']
    deck_off = {'power_deck': (30, -95, 0)}
    it = items_from(parts, main) + items_from(parts, ['power_deck'], deck_off)
    px = P['plate_ox']; py = P['plate_oy']
    labels = [((px+50, py+4, 58), "puck (the product)", (-170, -120)),
              ((px+128, py+40, 40), "bare BO motor in clamp", (-40, -230)),
              ((px+148+3, py+40, 40), "rotor (fan / flywheel)", (90, -150)),
              ((px+70, py+80, 14), "machine plate on 4 springs", (230, -330)),
              ((85, 3, 3), "base plate", (330, 90)),
              ((90, -60, 3), "power deck (buck + INA219)", (60, 110))]
    render(it, az=-48, el=24, title="machine_ecg rig v3: bare BO motor + device mount", labels=labels).save(os.path.join(IMG, "rigv3_assembly.png"))
    render(it, az=-90, el=0, title="Side view (device on the same plate as the motor)", W=1700, H=900).save(os.path.join(IMG, "rigv3_side.png"))
    render(it, az=0, el=89, title="Top view", W=1700, H=1000).save(os.path.join(IMG, "rigv3_top.png"))
    # exploded
    exp = {'puck_proxy': (0,0,80), 'strap': (0,0,110), 'motor_cradle_cap': (0,0,55), 'bo_motor_bare': (0,0,25), 'rotor': (45,0,0),
           'brake_post': (35,-10,0), 'brake_pad': (35,10,0), 'machine_plate': (0,0,0), 'hardware': (0,0,-1)}
    it2 = items_from(parts, ['base_plate','machine_plate','motor_cradle_body','motor_cradle_cap','bo_motor_bare','rotor','brake_post','brake_pad','puck_proxy','strap'], exp)
    render(it2, az=-48, el=22, title="Exploded view", W=1700, H=1150).save(os.path.join(IMG, "rigv3_exploded.png"))
    # device attachment close-up: plate + puck + strap, no motor
    it3 = items_from(parts, ['machine_plate','puck_proxy','strap'])
    render(it3, az=-35, el=28, title="How the device attaches: locator lips + 2 cable-tie straps through plate slots", W=1700, H=1000).save(os.path.join(IMG, "rigv3_device_mount.png"))
    # plate only (shows lips, slots)
    it4 = items_from(parts, ['machine_plate','motor_cradle_body','motor_cradle_cap','bo_motor_bare','rotor','brake_post','brake_pad'])
    render(it4, az=-40, el=35, title="Machine plate without the puck: lips, slots, cradle, rotor", W=1700, H=1000).save(os.path.join(IMG, "rigv3_plate.png"))
    print("done")
