"""All sim_*.png plots.  Reads sim/out/*.npz + results.json (written by run_scenarios.py).  ALL DATA SYNTHETIC.
Usage: python3.13 -I sim/plots.py
"""
import json, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import features as ft, fan_model as fm
from detector import DetectorConfig
OUT = os.path.join(HERE, "out"); IMG = os.path.join(os.path.dirname(HERE), "images")
os.makedirs(IMG, exist_ok=True)
C = dict(learn="#9ca3af", idle="#e5e7eb", ok="#2e9e5b", drift="#e0a100", alert="#d23f31",
         ours="#2f6fdb", fixed="#7a4fb5", ink="#1f2937", orange="#e07b00", teal="#0f9d9d")
LINE = ["#2f6fdb", "#e07b00", "#0f9d9d", "#b4308f", "#6b7280"]
plt.rcParams.update({"font.size": 12, "axes.grid": True, "grid.alpha": 0.25, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.titlesize": 13, "axes.labelsize": 12, "legend.fontsize": 10.5})
SCOL = ListedColormap([C["learn"], C["idle"], C["ok"], C["drift"], C["alert"]])
DISP = {0: 0, 4: 1, 1: 2, 2: 3, 3: 4}      # detector code -> display idx (priority order)
TITLES = {"F1": "F1 imbalance: 1x ramp +150 % over 24 h, +100 % step at 30 h", "F1s": "F1s sudden imbalance step +100 %",
          "F2": "F2 blocked airflow: current +8 %, temp rise +6 C", "F2b": "F2b blocked airflow, current -8 %",
          "F3": "F3 looseness: harmonics x4, impacts, mic 2-8 kHz +6 dB over 12 h", "F4": "F4 jolt: 30 s event at 6 h",
          "F5": "F5 bearing wear: exponential over 30 h", "N1": "N1 speed change 20 to 23 Hz (not a fault)",
          "DEMO": "Demo config (30 min learning) then F1 step"}
NAMES = ft.FEATURE_NAMES

def blocks(a, B, how):
    n = (len(a) // B) * B
    a = a[:n].reshape(-1, B, *a.shape[1:])
    return getattr(a, how)(axis=1)

def ribbon(ax, codes, t0, t1, label, cmap=SCOL, vmax=4):
    ax.imshow(codes[None, :], aspect="auto", cmap=cmap, vmin=0, vmax=vmax, extent=[t0, t1, 0, 1], interpolation="nearest")
    ax.set_yticks([]); ax.set_ylabel(label, rotation=0, ha="right", va="center", fontsize=11); ax.grid(False)
    for s in ax.spines.values(): s.set_visible(False)

def timeline(name, res, onset_h, win_s, unit="h", fname=None, d=None):
    d = d if d is not None else np.load(os.path.join(OUT, f"scen_{name}.npz"))
    m = res["scenarios"][name] if name in res["scenarios"] else res["demo_run"]
    B = max(int(round(60 / win_s)), 1) if unit == "h" else 1
    scale = 1.0 if unit == "h" else 60.0
    t = d["t_end_h"] * scale; tb = blocks(t, B, "max")
    e = d["e"].astype(float); on_i = int(round(onset_h * 3600 / win_s)); sc = ft.SCORED
    score = np.abs(e[on_i:, :][:, sc]).max(0)
    top = [sc[i] for i in np.argsort(score)[::-1][:4]]
    fig = plt.figure(figsize=(12, 8.4)); n_r = 5 if name == "N1" else 4
    gs = fig.add_gridspec(n_r, 1, height_ratios=[3.6, 1.7, 0.45, 0.45] + ([0.45] if name == "N1" else []), hspace=0.18)
    ax = fig.add_subplot(gs[0]); ah = fig.add_subplot(gs[1], sharex=ax)
    rs = [fig.add_subplot(gs[2 + k], sharex=ax) for k in range(n_r - 2)]
    for k, f in enumerate(top):
        ax.plot(tb, blocks(e[:, f], B, "mean"), color=LINE[k], lw=2, label=f"EWMA z: {NAMES[f]}")
    for y, lab in ((3, "DRIFT level |e|=3"), (6, "limit |e|=6")):
        ax.axhline(y, color=C["ink"], ls=":", lw=1); ax.text(tb[0], y + 0.15, lab, fontsize=9.5, color=C["ink"], va="bottom")
        ax.axhline(-y, color=C["ink"], ls=":", lw=0.8)
    tt = lambda s: None if s is None else (s / 3600.0 + onset_h) * scale
    for key, col, lab in (("first_drift_s", C["drift"], "first DRIFT"), ("first_alert_s", C["alert"], "first ALERT"),
                          ("first_fixed_alarm_s", C["fixed"], "fixed-threshold alarm")):
        if m.get(key) is not None:
            ax.axvline(tt(m[key]), color=col, lw=2, ls="--", label=lab)
    ax.axvline(onset_h * scale, color=C["ink"], lw=1.5, label="fault onset")
    y0, y1 = ax.get_ylim(); ax.set_ylim(y0, y1 + (y1 - y0) * 0.4)
    ax.set_ylabel("EWMA of robust z (sigma)"); ax.legend(loc="upper left", ncol=2, fontsize=10, framealpha=0.9)
    ax.set_title(f"{TITLES[name]}   [SYNTHETIC DATA]", loc="left")
    plt.setp(ax.get_xticklabels(), visible=False)
    h = d["health"].astype(float); h[(d["state"] == 4) | (d["state"] == 0)] = 100.0
    ah.plot(tb, blocks(h, B, "min"), color=C["ours"], lw=1.8)
    ah.set_ylim(0, 105); ah.set_ylabel("health score"); ah.axvline(onset_h * scale, color=C["ink"], lw=1.5)
    plt.setp(ah.get_xticklabels(), visible=False)
    st = np.vectorize(DISP.get)(d["state"].astype(int))
    ribbon(rs[0], blocks(st, B, "max"), tb[0], tb[-1], "ours  ")
    ribbon(rs[1], blocks(d["fixed"].astype(int), B, "max"), tb[0], tb[-1], "fixed  ", ListedColormap([C["ok"], C["fixed"]]), 1)
    if name == "N1":
        ribbon(rs[2], blocks(d["mode"].astype(int), B, "max"), tb[0], tb[-1], "banner  ", ListedColormap([C["idle"], C["teal"]]), 1)
    for r in rs[:-1]: plt.setp(r.get_xticklabels(), visible=False)
    rs[-1].set_xlabel("time since scenario start (hours)" if unit == "h" else "time since start (minutes)")
    ax.set_xlim(tb[0], tb[-1])
    leg = [Patch(color=C[k], label=l) for k, l in (("learn", "LEARNING"), ("idle", "IDLE"), ("ok", "OK"), ("drift", "DRIFT"), ("alert", "ALERT"))]
    leg += [Patch(color=C["fixed"], label="fixed alarm")] + ([Patch(color=C["teal"], label="SPEED CHANGED banner")] if name == "N1" else [])
    fig.legend(handles=leg, loc="lower center", ncol=7, frameon=False, fontsize=10.5, bbox_to_anchor=(0.5, -0.005))
    fig.subplots_adjust(left=0.12, right=0.98, top=0.95, bottom=0.12)
    fig.savefig(os.path.join(IMG, fname or f"sim_timeline_{name}.png"), dpi=140); plt.close(fig)

def holdout(res):
    d = np.load(os.path.join(OUT, "main.npz")); n0 = int(res["detector_cfg"]["learn_windows"]); B = 6
    t = d["t_end_h"][n0:] - d["t_end_h"][n0]
    h = d["health"][n0:].astype(float); st = d["state"][n0:].astype(int)
    z = np.abs(d["z"][n0:]); zm = np.where(st[:, None] == 4, 0, z)[:, ft.SCORED].max(1)
    fig = plt.figure(figsize=(12, 7.4)); gs = fig.add_gridspec(4, 1, height_ratios=[2, 2.2, 0.45, 0.45], hspace=0.2)
    a = fig.add_subplot(gs[0]); b = fig.add_subplot(gs[1], sharex=a); r1 = fig.add_subplot(gs[2], sharex=a); r2 = fig.add_subplot(gs[3], sharex=a)
    tb = blocks(t, B, "max")
    a.plot(tb, blocks(np.where(st == 4, 100, h), B, "min"), color=C["ours"], lw=1.4); a.set_ylim(0, 105); a.set_ylabel("health score (1-min min)")
    a.set_title("Healthy 48 h holdout after 72 h learning  [SYNTHETIC DATA]", loc="left"); plt.setp(a.get_xticklabels(), visible=False)
    b.semilogy(tb, np.maximum(blocks(zm, B, "max"), 0.05), color=C["ours"], lw=1); b.axhline(6, color=C["alert"], ls="--", lw=1.5)
    b.text(tb[0] + 0.3, 7, "ALERT level |z|=6 (needs 3 of 4 windows)", color=C["alert"], fontsize=10)
    b.set_ylabel("max |z| per minute"); b.set_ylim(0.1, 3000); plt.setp(b.get_xticklabels(), visible=False)
    ribbon(r1, blocks(np.vectorize(DISP.get)(st), B, "max"), tb[0], tb[-1], "ours  ")
    ribbon(r2, blocks(d["fixed"][n0:].astype(int), B, "max"), tb[0], tb[-1], "fixed  ", ListedColormap([C["ok"], C["fixed"]]), 1)
    plt.setp(r1.get_xticklabels(), visible=False); r2.set_xlabel("time into holdout (hours)"); a.set_xlim(tb[0], tb[-1])
    ho = res["holdout"]
    a.text(0.99, 0.08, f"ALERT events {ho['alert_events']}   DRIFT events {ho['drift_events']}   fixed-threshold alarms {ho['fixed_alarm_events']}", transform=a.transAxes, ha="right", fontsize=11)
    fig.subplots_adjust(left=0.1, right=0.98, top=0.95, bottom=0.08); fig.savefig(os.path.join(IMG, "sim_holdout_health.png"), dpi=140); plt.close(fig)

def spectra(res):
    cfg = fm.FanConfig(); seed = res["seed"]
    cases = [("healthy", None, 0.0), ("F1 imbalance (+250 %)", "F1", 35 * 3600.0), ("F3 looseness", "F3", 20 * 3600.0),
             ("F5 bearing wear", "F5", 36 * 3600.0), ("F4 jolt", "F4", 6 * 3600.0 + 5)]
    cols = [C["ink"], LINE[0], LINE[1], LINE[2], LINE[3]]
    fig, ax = plt.subplots(3, 1, figsize=(11.5, 12.5)); store = []
    for (nm, fault, tr), col in zip(cases, cols):
        acc_v = acc_m = acc_c = 0; K = 6
        for k in range(K):
            st = fm.FanState(); t0 = 1000000.0
            p, _ = fm.trajectory(cfg, st, 1, t0 + 100 * k, fault, seed, 500 + k, scen_t0=t0 + 100 * k - tr)
            p["tap_amp"][:] = 0; p["ev_db"][:] = 0
            v, mic, cur, tm, td = fm.render_window(cfg, p, 0, seed, 500 + k)
            vg = (v.astype(float) / ft.VIB_LSB_PER_G); vg -= vg.mean(0)
            f, ps = ft.welch_psd(vg, ft.FS_VIB, 1024, 512); acc_v = acc_v + ps.sum(1) / K
            fmc, pm = ft.welch_psd(mic / ft.MIC_FS, ft.FS_MIC, 1024, 1024); acc_m = acc_m + pm[:, 0] / K
            x = cur.astype(float) * 3.1 / 4095; x -= x.mean(); X = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2; acc_c = acc_c + X / K
        store.append((nm, col, acc_v, acc_m, acc_c))
    fc = np.fft.rfftfreq(4096, 1 / 4000.0); norm = store[0][4].max()
    for k, (nm, col, acc_v, acc_m, acc_c) in list(enumerate(store))[::-1]:
        kw = dict(color=col, lw=1.8, label=nm, zorder=5) if k == 0 else dict(color=col, lw=1.4, label=nm, zorder=3)
        if k == 0: kw["ls"] = "--"; kw["color"] = "black"
        ax[0].semilogy(f, acc_v, **kw); ax[1].plot(fmc, 10 * np.log10(acc_m + 1e-30), **kw); ax[2].semilogy(fc, acc_c / norm, **kw)
    ax[0].set_xlim(0, 500); ax[0].set_xlabel("frequency (Hz)"); ax[0].set_ylabel("vibration PSD, 3 axes (g$^2$/Hz)")
    ax[0].set_title("MPU-6050 vibration: peaks at 1x (20 Hz), 2x, 3x blade, 100 Hz; noise floor from the sensor  [SYNTHETIC]", loc="left"); ax[0].legend(ncol=2)
    ax[1].set_xscale("log"); ax[1].set_xlim(30, 8000); ax[1].set_ylim(-150, -55); ax[1].set_xlabel("frequency (Hz)"); ax[1].set_ylabel("mic PSD (dBFS$^2$/Hz)")
    ax[1].set_title("Microphone: pink airflow noise, blade-pass tone, 100 Hz hum; F3/F5 add 2-8 kHz energy  [SYNTHETIC]", loc="left"); ax[1].legend(ncol=2)
    ax[2].set_xlim(0, 450); ax[2].set_ylim(1e-8, 2); ax[2].set_xlabel("frequency (Hz)"); ax[2].set_ylabel("current spectrum (rel. to healthy 50 Hz)")
    ax[2].set_title("Motor current: 50 Hz fundamental with H3, H5, H7; F4 jolt raises amplitude  [SYNTHETIC]", loc="left")
    for h in (1, 3, 5, 7): ax[2].axvline(50 * h, color=C["idle"], lw=6, zorder=0)
    ax[2].legend(ncol=2); fig.tight_layout(); fig.savefig(os.path.join(IMG, "sim_spectra.png"), dpi=140); plt.close(fig)

def detection_summary(res, res2):
    S = ["F1", "F1s", "F2", "F2b", "F3", "F4", "F5"]; sc = res["scenarios"]; CEIL = 30.0
    def fd(m):
        v = [x for x in (m["first_drift_s"], m["first_alert_s"]) if x is not None]
        return min(v) / 3600.0 if v else None
    fig, ax = plt.subplots(1, 2, figsize=(14, 5.8), gridspec_kw=dict(width_ratios=[1.35, 1]))
    x = np.arange(len(S)); w = 0.27
    for k, (lab, col, fn) in enumerate((("ours: first DRIFT or ALERT", C["ours"], lambda m: fd(m)),
                                        ("ours: first ALERT", C["orange"], lambda m: None if m["first_alert_s"] is None else m["first_alert_s"] / 3600.0),
                                        ("fixed threshold", C["fixed"], lambda m: None if m["first_fixed_alarm_s"] is None else m["first_fixed_alarm_s"] / 3600.0))):
        vals = [fn(sc[s]) for s in S]; lat = np.array([max(v, 0.004) if v is not None else CEIL for v in vals])
        bars = ax[0].bar(x + (k - 1) * w, lat, w, color=col, label=lab)
        for b, v in zip(bars, vals):
            if v is None:
                b.set_hatch("///"); b.set_alpha(0.35); ax[0].text(b.get_x() + w / 2, CEIL * 1.05, "missed", ha="center", fontsize=9, rotation=90, va="bottom")
            else:
                ax[0].text(b.get_x() + w / 2, max(v, 0.004) * 1.15, (f"{v*3600:.0f} s" if v < 0.1 else f"{v:.1f} h"), ha="center", fontsize=8.5, rotation=90, va="bottom")
    ax[0].set_yscale("log"); ax[0].set_ylim(0.003, 400); ax[0].set_xticks(x); ax[0].set_xticklabels(S)
    ax[0].set_ylabel("detection latency after onset (h, log)"); ax[0].set_title("Detection latency: ours vs fixed threshold  [SYNTHETIC]", loc="left"); ax[0].legend(loc="upper left", fontsize=9.5)
    # lead time
    S2 = ["F1", "F3", "F5", "F2"]; xs = np.arange(len(S2))
    l1 = [sc[s]["lead_vs_alert_h"] or 0 for s in S2]
    l2 = [sc[s]["lead_vs_fixed_h"] if sc[s]["lead_vs_fixed_h"] is not None else np.nan for s in S2]
    ax[1].bar(xs - 0.2, l1, 0.38, color=C["drift"], label="DRIFT warns before our own ALERT")
    ax[1].bar(xs + 0.2, np.nan_to_num(l2), 0.38, color=C["fixed"], label="our first detection before fixed alarm")
    for xx, v, s in zip(xs, l2, S2):
        if np.isnan(v): ax[1].text(xx + 0.2, 0.3, "fixed never\nalarmed", ha="center", fontsize=9, rotation=90, va="bottom", color=C["ink"])
    ax[1].axhline(0, color=C["ink"], lw=1); ax[1].set_xticks(xs); ax[1].set_xticklabels(S2); ax[1].set_ylabel("lead time (h)")
    y0, y1 = ax[1].get_ylim(); ax[1].set_ylim(y0, y1 * 1.3)
    ax[1].set_title("Lead time of early warning  [SYNTHETIC]", loc="left"); ax[1].legend(fontsize=9.5, loc="upper right")
    fig.tight_layout(); fig.savefig(os.path.join(IMG, "sim_detection_summary.png"), dpi=140); plt.close(fig)

def false_alarms(res, res2):
    rows = [("spec-literal detector\n(idle 0.005 g, no temp range floor)", res["holdout_ablation_spec_literal"]),
            ("+ idle gate 0.015 g", res["holdout_ablation_temp_range_spec"] if False else None),
            ("+ idle 0.015 g (temp range as spec)", res["holdout_ablation_temp_range_spec"]),
            ("idle 0.005 g, temp range floor 1 C", res["holdout_ablation_idle_vib_0p005"]),
            ("PRIMARY: idle 0.015 g + temp range floor 1 C", res["holdout"])]
    rows = [(a, b) for a, b in rows if b is not None]
    if res2: rows.append(("PRIMARY + clip |z|<=10 before EWMA (proposed)", res2["holdout"]))
    fig, ax = plt.subplots(figsize=(12, 5.6)); y = np.arange(len(rows))
    ax.barh(y + 0.2, [r[1].get("drift_events", 0) for r in rows], 0.38, color=C["drift"], label="our DRIFT events")
    ax.barh(y - 0.2, [r[1].get("alert_events", 0) for r in rows], 0.38, color=C["alert"], label="our ALERT events")
    for yy, (n, r) in zip(y, rows):
        ax.text(r.get("drift_events", 0) + 0.1, yy + 0.2, str(r.get("drift_events", 0)), va="center"); ax.text(r.get("alert_events", 0) + 0.1, yy - 0.2, str(r.get("alert_events", 0)), va="center")
    ax.set_yticks(y); ax.set_yticklabels([r[0] for r in rows], fontsize=10.5); ax.invert_yaxis()
    ax.set_xlabel("false events in the healthy 48 h holdout"); ax.legend(loc="lower right")
    ax.set_title(f"False alarms, healthy holdout (fixed-threshold comparator: {res['holdout']['fixed_alarm_events']} events)  [SYNTHETIC]", loc="left")
    fig.tight_layout(); fig.savefig(os.path.join(IMG, "sim_false_alarms.png"), dpi=140); plt.close(fig)

def baseline_hist(res):
    bl = res["baseline"]; d = np.load(os.path.join(OUT, "main.npz"))
    fig, ax = plt.subplots(1, 3, figsize=(16, 5.6), gridspec_kw=dict(width_ratios=[1.3, 1, 1.2]))
    names = [b["name"] for b in bl]; v = [b["dmedian_over_s"] for b in bl]
    ax[0].barh(range(len(bl)), v, color=[C["alert"] if x > 0.1 else C["ours"] for x in v]); ax[0].axvline(0.1, color=C["ink"], ls="--")
    ax[0].set_yticks(range(len(bl))); ax[0].set_yticklabels(names, fontsize=10); ax[0].invert_yaxis()
    ax[0].set_xlabel("|histogram median - exact median| / scale s"); ax[0].set_title("Median agreement (limit 0.1 s)", loc="left")
    sh = np.array([b["scale_hist"] for b in bl]); se = np.array([max(b["scale_exact"], 1e-4) for b in bl])
    ax[1].loglog(se, sh, "o", color=C["ours"])
    for i, b in enumerate(bl):
        if b["name"] in ("cur_crest", "temp_motor_c", "vib_hf_g"): ax[1].annotate(b["name"], (se[i], sh[i]), fontsize=8.5, xytext=(4, 4), textcoords="offset points")
    lim = [min(se.min(), sh.min()) * 0.7, max(se.max(), sh.max()) * 1.5]; ax[1].plot(lim, lim, color=C["ink"], lw=1)
    ax[1].set_xlabel("exact scale 1.4826 MAD (no floor)"); ax[1].set_ylabel("histogram scale incl. floor"); ax[1].set_title("Scale: floors dominate when MAD is tiny", loc="left")
    i = ft.IDX["temp_motor_c"]; edges = np.linspace(d["lo"][i], d["hi"][i], 513); ctr = (edges[1:] + edges[:-1]) / 2
    ax[2].bar(ctr, d["hist"][i], width=edges[1] - edges[0], color=C["ours"]); ax[2].axvline(bl[i]["median_hist"], color=C["alert"], lw=2, label="median")
    ax[2].set_xlim(37, 49); ax[2].set_xlabel("temp_motor_c (deg C)"); ax[2].set_ylabel("count (512 bins)"); ax[2].legend()
    ax[2].set_title(f"temp_motor_c histogram (range from 1 h buffer)\nwith range floor 1 C; {bl[i]['clipped_frac']*100:.0f} % clipped", loc="left", fontsize=11.5)
    fig.suptitle("Histogram baseline versus exact median/MAD after 72 h learning  [SYNTHETIC]", fontsize=13)
    fig.tight_layout(rect=[0, 0, 1, 0.94]); fig.savefig(os.path.join(IMG, "sim_baseline_hist.png"), dpi=140); plt.close(fig)

def ttl_acc(res):
    fig, ax = plt.subplots(figsize=(7.5, 6.5)); mx = 0
    for k, s in enumerate(("F1", "F3", "F5")):
        d = np.load(os.path.join(OUT, f"scen_{s}.npz")); on = int(6 * 360); P = []; A = []
        for i in np.flatnonzero(d["tick"] & np.isfinite(d["ttl"])):
            if i < on: continue
            f = int(d["ttl_f"][i]); sg = np.sign(d["e"][i, f]); j = np.flatnonzero(sg * d["e"][i:, f] >= 6.0)
            if len(j) == 0 or j[0] == 0: continue
            P.append(d["ttl"][i]); A.append((d["t_end_h"][i + j[0]] - d["t_end_h"][i]))
        ax.plot(A, P, "o", ms=5, color=LINE[k], label=f"{s} (n={len(P)})"); mx = max([mx] + A + P)
    ax.plot([0.01, mx], [0.01, mx], color=C["ink"], lw=1, label="perfect"); ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("actual time until EWMA reaches 6 sigma (h)"); ax.set_ylabel("predicted TTL (h)")
    ax.set_title("Time-to-limit prediction at each 10-min slope sample  [SYNTHETIC]", loc="left", fontsize=12); ax.legend()
    fig.tight_layout(); fig.savefig(os.path.join(IMG, "sim_ttl_accuracy.png"), dpi=140); plt.close(fig)

def confusion(res, res2):
    fig, ax = plt.subplots(1, 3, figsize=(16, 5.2), gridspec_kw=dict(width_ratios=[1, 1, 1.35]))
    for a, (k, col) in zip(ax[:2], (("ours", C["ours"]), ("fixed", C["fixed"]))):
        c = res["window_confusion"][k]; M = np.array([[c["TN"], c["FP"]], [c["FN"], c["TP"]]])
        a.imshow(M / M.sum(1, keepdims=True), cmap="Blues", vmin=0, vmax=1)
        for i in range(2):
            for j in range(2): a.text(j, i, f"{M[i,j]:,}\n({M[i,j]/M[i].sum()*100:.1f} %)", ha="center", va="center", fontsize=12, color="black")
        a.set_xticks([0, 1]); a.set_xticklabels(["no alarm", "alarm"]); a.set_yticks([0, 1]); a.set_yticklabels(["healthy", "fault active"], rotation=90, va="center")
        a.set_title("Ours (DRIFT or ALERT)" if k == "ours" else "Fixed threshold", loc="left"); a.set_xlabel("predicted"); a.set_ylabel("truth"); a.grid(False)
    hints = ["imbalance", "looseness", "bearing/rub", "load/electrical", "overheating/airflow", "airflow/blade", "none"]
    truths = ["imbalance", "looseness", "bearing/rub", "overheating/airflow"]
    M = np.zeros((len(truths), len(hints)))
    for s, v in res["attribution"].items():
        M[truths.index(v["truth"]), hints.index(v["predicted"] or "none")] += 1
    a = ax[2]; a.imshow(M, cmap="Greens", vmin=0, vmax=max(M.max(), 1))
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            if M[i, j]: a.text(j, i, int(M[i, j]), ha="center", va="center", fontsize=13)
    a.set_xticks(range(len(hints))); a.set_xticklabels(hints, rotation=35, ha="right", fontsize=10); a.set_yticks(range(len(truths))); a.set_yticklabels(truths, fontsize=10)
    a.set_title(f"Attribution at first detection ({res['attribution_correct']}/{res['attribution_n']} correct)", loc="left", fontsize=12); a.set_xlabel("predicted hint"); a.set_ylabel("true fault"); a.grid(False)
    fig.suptitle("Window-level confusion (holdout + all scenarios) and fault attribution  [SYNTHETIC]", fontsize=13)
    fig.tight_layout(rect=[0, 0, 1, 0.94]); fig.savefig(os.path.join(IMG, "sim_confusion.png"), dpi=140); plt.close(fig)

def main():
    res = json.load(open(os.path.join(OUT, "results.json")))
    p2 = os.path.join(OUT, "final_clip10", "results.json"); res2 = json.load(open(p2)) if os.path.exists(p2) else None
    for s in ("F1", "F2", "F3", "F4", "F5", "N1", "F1s", "F2b"):
        if s in ("F1s", "F2b"): continue
        timeline(s, res, 6.0, res["win_s"])
    timeline("DEMO", res, 1.0, 10.0, unit="min", fname="sim_timeline_demo.png")
    holdout(res); spectra(res); detection_summary(res, res2); false_alarms(res, res2); baseline_hist(res); ttl_acc(res); confusion(res, res2)
    print("plots written to", IMG)

if __name__ == "__main__":
    main()
