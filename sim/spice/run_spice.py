"""Run the S4 SPICE checks through KiCad's bundled libngspice (ctypes; no ngspice CLI installed).
Usage: python3.13 -I sim/spice/run_spice.py     -> images/spice_*.png, sim/out/spice_results.json
"""
import ctypes as C, json, math, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
LIB = "/Applications/KiCad/KiCad.app/Contents/Frameworks/libngspice.0.dylib"
IMG = os.path.join(ROOT, "images"); OUT = os.path.join(ROOT, "sim", "out")
os.makedirs(IMG, exist_ok=True); os.makedirs(OUT, exist_ok=True)

class VecInfo(C.Structure):
    _fields_ = [("name", C.c_char_p), ("type", C.c_int), ("flags", C.c_short),
                ("realdata", C.POINTER(C.c_double)), ("compdata", C.c_void_p), ("length", C.c_int)]

class NG:
    def __init__(self):
        self.lib = C.CDLL(LIB)
        self.log = []
        cb = C.CFUNCTYPE(C.c_int, C.c_char_p, C.c_int, C.c_void_p)
        self._p = cb(lambda s, i, u: (self.log.append(s.decode(errors="ignore")), 0)[1])
        self._s = cb(lambda s, i, u: 0)
        ex = C.CFUNCTYPE(C.c_int, C.c_int, C.c_bool, C.c_bool, C.c_int, C.c_void_p)
        self._x = ex(lambda a, b, c, d, u: 0)
        bg = C.CFUNCTYPE(C.c_int, C.c_bool, C.c_int, C.c_void_p)
        self._b = bg(lambda a, b, u: 0)
        self.lib.ngSpice_Init.argtypes = [cb, cb, ex, C.c_void_p, C.c_void_p, bg, C.c_void_p]
        self.lib.ngSpice_Init(self._p, self._s, self._x, None, None, self._b, None)
        self.lib.ngGet_Vec_Info.restype = C.POINTER(VecInfo)
        self.lib.ngGet_Vec_Info.argtypes = [C.c_char_p]
    def run(self, netlist):
        self.log.clear()
        self.lib.ngSpice_Command(b"destroy all")
        lines = [l.encode() for l in netlist.splitlines() if l.strip()]
        arr = (C.c_char_p * (len(lines) + 1))(*lines, None)
        self.lib.ngSpice_Circ(arr)
        self.lib.ngSpice_Command(b"run")
    def vec(self, name):
        p = self.lib.ngGet_Vec_Info(name.encode())
        if not p:
            raise RuntimeError(f"vector {name} missing; log tail: {self.log[-5:]}")
        v = p.contents
        return np.ctypeslib.as_array(v.realdata, shape=(v.length,)).copy()

def tmpl(name, **kw):
    s = open(os.path.join(HERE, name)).read()
    for k, v in kw.items():
        s = s.replace("{" + k + "}", str(v))
    return s

PAL = dict(blue="#2f6fdb", orange="#e07b00", green="#2e9e5b", red="#d23f31", grey="#6b7280", purple="#7a4fb5")
plt.rcParams.update({"font.size": 12, "axes.grid": True, "grid.alpha": 0.3, "axes.spines.top": False, "axes.spines.right": False})

def main():
    ng = NG()
    res = {}
    # ---------------- CT front end ----------------
    cases = [0.1, 0.3, 0.9, 1.2]
    fig, ax = plt.subplots(1, 2, figsize=(13, 5.2), gridspec_kw=dict(width_ratios=[2.2, 1]))
    cols = [PAL["blue"], PAL["green"], PAL["orange"], PAL["red"]]
    res["ct"] = {}
    for I, c in zip(cases, cols):
        ng.run(tmpl("ct_frontend.cir", IPK_SEC=f"{I*math.sqrt(2)/2000:.9g}", IRMS=I, R3="2.2k"))
        t, vadc, vmid = ng.vec("time"), ng.vec("v(adc)"), ng.vec("v(vmid)")
        m = t >= 0.3                      # after the bias has settled
        lo, hi = float(vadc[m].min()), float(vadc[m].max())
        res["ct"][str(I)] = dict(v_min=lo, v_max=hi, v_pp=hi - lo,
                                 within_0p15_3p10=bool(lo >= 0.15 and hi <= 3.10),
                                 adc_counts_pp=(hi - lo) / 3.1 * 4095)
        ax[0].plot(t * 1e3, vadc, color=c, lw=1.4, label=f"{I} A rms  ({lo:.2f}-{hi:.2f} V)")
    ax[0].axhspan(3.10, 3.8, color=PAL["red"], alpha=0.08); ax[0].axhline(3.10, color=PAL["red"], ls="--", lw=1)
    ax[0].axhline(0.15, color=PAL["grey"], ls="--", lw=1); ax[0].text(0.6, 3.14, "ADC full scale 3.10 V (clips above)", color=PAL["red"], fontsize=10)
    ax[0].set_xlim(300, 380); ax[0].set_xlabel("time since power-on (ms)"); ax[0].set_ylabel("ADC pin voltage (V)")
    ax[0].set_title("CT front end: ADC pin voltage vs primary current (SPICE)"); ax[0].legend(loc="lower left", fontsize=10)
    # open-burden fault: R3 missing, 1.2 A primary
    ng.run(tmpl("ct_frontend.cir", IPK_SEC=f"{1.2*math.sqrt(2)/2000:.9g}", IRMS=1.2, R3="1G"))
    t, vct, vadc = ng.vec("time"), ng.vec("v(ct_a)"), ng.vec("v(adc)")
    i_r4 = (vct - vadc) / 10e3                       # current through R4 into the pin clamps
    m = t >= 0.3
    res["open_burden"] = dict(v_ct_a_max=float(vct[m].max()), v_ct_a_min=float(vct[m].min()),
                              peak_gpio_current_mA=float(np.abs(i_r4[m]).max() * 1e3),
                              adc_pin_max=float(vadc[m].max()), adc_pin_min=float(vadc[m].min()),
                              pass_lt_1mA=bool(np.abs(i_r4[m]).max() < 1e-3))
    ax[1].plot(t[m] * 1e3, i_r4[m] * 1e3, color=PAL["red"], lw=1.4)
    ax[1].set_xlim(300, 340); ax[1].set_xlabel("time (ms)"); ax[1].set_ylabel("current into ADC pin (mA)")
    ax[1].set_title("Open-burden fault, 1.2 A\n(peak %.2f mA, limit 1 mA)" % res["open_burden"]["peak_gpio_current_mA"], fontsize=12)
    fig.suptitle("SPICE: SCT-013-000 + 2.2 kohm burden + 1.65 V bias   [simulation, not measured]", fontsize=13)
    fig.tight_layout(rect=[0, 0, 1, 0.94]); fig.savefig(os.path.join(IMG, "spice_ct_frontend.png"), dpi=150); plt.close(fig)
    # ---------------- VMID start-up ----------------
    ng.run(tmpl("ct_frontend.cir", IPK_SEC="0", IRMS=0, R3="2.2k"))
    t, vm = ng.vec("time"), ng.vec("v(vmid)")
    tgt = 1.65; band = 0.01 * tgt
    outside = np.flatnonzero(np.abs(vm - tgt) > band)
    t_settle = float(t[outside[-1]]) if len(outside) else 0.0
    res["vmid"] = dict(settle_1pct_s=t_settle, final_v=float(vm[-1]), pass_lt_0p3s=bool(t_settle < 0.3),
                       tau_theory_s=5e3 * 11e-6)
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    ax.plot(t * 1e3, vm, color=PAL["blue"], lw=2, label="VMID")
    ax.axhspan(tgt - band, tgt + band, color=PAL["green"], alpha=0.2, label="1 % band")
    ax.axvline(t_settle * 1e3, color=PAL["red"], ls="--", label=f"settles at {t_settle*1e3:.0f} ms")
    ax.axvline(300, color=PAL["grey"], ls=":", label="0.3 s limit")
    ax.set_xlabel("time since power-on (ms)"); ax.set_ylabel("VMID (V)"); ax.set_title("VMID bias start-up (10k/10k, C1 10 uF + C2 1 uF)  [SPICE]")
    ax.legend(loc="lower right"); fig.tight_layout(); fig.savefig(os.path.join(IMG, "spice_vmid_startup.png"), dpi=150); plt.close(fig)
    # ---------------- buzzer ----------------
    fig, axs = plt.subplots(2, 2, figsize=(13, 7), sharex="col")
    res["buzzer"] = {}
    for k, (nm, comp) in enumerate([("passive 42 ohm + 3 mH", "Rb v33 x 42\nLb x d 3m"), ("active 110 ohm", "Rb v33 d 110")]):
        ng.run(tmpl("buzzer.cir", BUZ=comp))
        t, vd, vg = ng.vec("time"), ng.vec("v(d)"), ng.vec("v(g)")
        ib = (3.3 - vd) / (42.0 if k == 0 else 110.0)           # resistive estimate (steady on-state)
        late = t >= 5e-3
        on = late & (vg > 3.0)
        vds_on = float(np.median(vd[on]))
        i_on = float(np.median((3.3 - vd[on]) / (42.0 if k == 0 else 110.0)))
        res["buzzer"][nm] = dict(vds_on_mV=vds_on * 1e3, i_on_mA=i_on * 1e3,
                                 vds_on_at_30mA_mV=vds_on / max(i_on, 1e-9) * 0.030 * 1e3,
                                 vds_peak_off_V=float(vd[late].max()), vgs_on_V=float(np.median(vg[on])),
                                 pass_vds_lt_0p1V=bool(vds_on / max(i_on, 1e-9) * 0.030 < 0.1))
        a = axs[0, k]; a.plot(t * 1e3, vg, color=PAL["orange"], label="gate"); a.plot(t * 1e3, vd, color=PAL["blue"], label="drain")
        a.set_title(f"Buzzer {nm}"); a.set_ylabel("V"); a.legend(loc="upper right")
        a = axs[1, k]; a.plot(t * 1e3, vd * 1e3, color=PAL["blue"]); a.set_ylim(-5, 60)
        a.set_ylabel("drain voltage, on-state (mV)"); a.set_xlabel("time (ms)")
        a.text(0.02, 0.8, f"Vds on = {vds_on*1e3:.1f} mV at {i_on*1e3:.0f} mA\n(= {res['buzzer'][nm]['vds_on_at_30mA_mV']:.1f} mV at 30 mA)\nflyback peak {res['buzzer'][nm]['vds_peak_off_V']:.2f} V", transform=a.transAxes, fontsize=11)
        a.set_xlim(5, 8)
        axs[0, k].set_xlim(5, 8)
    fig.suptitle("SPICE: SI2302 low-side buzzer driver, 2.7 kHz PWM, M7 flyback   [simulation]", fontsize=13)
    fig.tight_layout(rect=[0, 0, 1, 0.94]); fig.savefig(os.path.join(IMG, "spice_buzzer.png"), dpi=150); plt.close(fig)
    res["engine"] = "libngspice (KiCad bundled) via ctypes; no ngspice CLI installed"
    json.dump(res, open(os.path.join(OUT, "spice_results.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))

if __name__ == "__main__":
    main()
