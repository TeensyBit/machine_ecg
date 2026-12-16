"""Run the full S4 timeline: 72 h learning + 48 h healthy holdout, then fault scenarios
forked from the learned state.  Writes sim/out/*.npz, results.json, golden_vectors.json.
ALL DATA IS SYNTHETIC.
Usage: python3.13 -I sim/run_scenarios.py [--seed N] [--tune] [--fast]
"""
import argparse, copy, json, multiprocessing as mp, os, sys, time
import numpy as np
from dataclasses import replace
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")
import fan_model as fm
import features as ft
from detector import (Detector, DetectorConfig, STATE_CODE, LEARNING, OK, DRIFT, ALERT, IDLE, HINT)

OUT = os.path.join(HERE, "out")
FINAL_SEED, TUNE_SEED = 20261216, 7
SCEN = ["F1", "F1s", "F2", "F2b", "F3", "F4", "F5", "N1"]
TRUTH_HINT = {"F1": "imbalance", "F1s": "imbalance", "F2": "overheating/airflow",
              "F2b": "overheating/airflow", "F3": "looseness", "F5": "bearing/rub"}
ONSET_H, SCEN_H = 6.0, 36.0
FIXED_RULES = {"vib_rms_g": 0.05, "cur_rms_a": 0.35, "temp_motor_c": 50.0, "snd_rms_dbfs": -30.0}

_G = {}
def _work(args):
    lo, hi = args
    cfg, p, seed, seg = _G["cfg"], _G["p"], _G["seed"], _G["seg"]
    return np.array([ft.compute_features(*fm.render_window(cfg, p, i, seed, seg)) for i in range(lo, hi)])

def extract(cfg, p, seed, seg, procs=8, chunk=400):
    n = len(p["t"])
    _G.update(cfg=cfg, p=p, seed=seed, seg=seg)
    jobs = [(a, min(a + chunk, n)) for a in range(0, n, chunk)]
    with mp.get_context("fork").Pool(procs) as pool:
        parts = pool.map(_work, jobs)
    return np.vstack(parts)

def fixed_alarm(F):
    a = np.zeros(len(F), bool)
    for k, th in FIXED_RULES.items():
        a |= F[:, ft.IDX[k]] > th
    return a

def run_detector(det, F):
    n = len(F)
    r = dict(state=np.zeros(n, np.int8), health=np.zeros(n, np.int16), top=np.full(n, -1, np.int16),
             ttl=np.full(n, np.nan), ttl_f=np.full(n, -1, np.int16), mode=np.zeros(n, bool),
             drift=np.zeros(n, bool), alert=np.zeros(n, bool), tick=np.zeros(n, bool),
             z=np.zeros((n, ft.NFEAT), np.float32), e=np.zeros((n, ft.NFEAT), np.float32))
    for i in range(n):
        o = det.update(F[i])
        r["state"][i] = STATE_CODE[o.state]
        if o.idle:
            continue
        r["health"][i], r["top"][i], r["ttl"][i], r["ttl_f"][i] = o.health, o.top, o.ttl_h, o.ttl_feat
        r["mode"][i], r["drift"][i], r["alert"][i], r["tick"][i] = o.mode, o.drift, o.alert, o.slope_tick
        if o.z is not None:
            r["z"][i], r["e"][i] = o.z, o.e
    return r

def events(mask, gap=6):
    """Rising edges of a boolean series, merging gaps shorter than `gap` windows."""
    idx = np.flatnonzero(mask)
    if len(idx) == 0:
        return []
    ev = [idx[0]]
    for a, b in zip(idx[:-1], idx[1:]):
        if b - a > gap:
            ev.append(b)
    return ev

def first(mask, start=0):
    idx = np.flatnonzero(mask[start:])
    return int(idx[0]) + start if len(idx) else None

def scenario_metrics(name, F, r, fixed, t_h, win_s, onset_h, truth):
    """t_h = window END time in hours since scenario start."""
    n = len(F)
    on_i = int(round(onset_h * 3600 / win_s))
    m = {"name": name, "onset_h": onset_h, "windows": n}
    st = r["state"]
    drift_f = r["drift"] & (st != STATE_CODE[IDLE]); alert_f = r["alert"] & (st != STATE_CODE[IDLE])
    pre = slice(0, on_i)
    m["pre_onset_alert_windows"] = int(alert_f[pre].sum()); m["pre_onset_drift_windows"] = int(drift_f[pre].sum())
    m["pre_onset_fixed_alarm_windows"] = int(fixed[pre].sum())
    def T(i):
        return None if i is None else float(t_h[i] * 3600.0 - onset_h * 3600.0)  # seconds after onset
    id_ = first(drift_f, on_i); ia = first(alert_f, on_i); ifx = first(fixed, on_i)
    imd = first(r["mode"], on_i)
    m["first_drift_s"], m["first_alert_s"], m["first_fixed_alarm_s"] = T(id_), T(ia), T(ifx)
    m["mode_banner_s"] = T(imd)
    m["detected"] = bool(id_ is not None or ia is not None)
    m["detected_fixed"] = ifx is not None
    first_any = min([i for i in (id_, ia) if i is not None], default=None)
    m["first_detect_s"] = T(first_any)
    m["lead_vs_alert_h"] = None if (id_ is None or ia is None) else (T(ia) - T(id_)) / 3600.0
    m["lead_vs_fixed_h"] = None if (first_any is None or ifx is None) else (T(ifx) - T(first_any)) / 3600.0
    ew = np.abs(r["e"][:, ft.SCORED]).max(1)
    i6 = first(ew >= 6.0, on_i)
    m["ewma6_s"] = T(i6)
    m["drift_before_ewma6"] = None if id_ is None else bool(i6 is None or id_ < i6)
    # attribution at first detection
    if first_any is not None:
        tp = int(r["top"][first_any]); m["top_feature"] = ft.FEATURE_NAMES[tp]; m["hint"] = HINT[ft.FEATURE_NAMES[tp]]
    else:
        m["top_feature"] = m["hint"] = None
    m["top_feature_at_peak_alert"] = None
    if ia is not None:
        zz = np.abs(r["z"][ia:ia + 30]).max(0); m["top_feature_at_peak_alert"] = ft.FEATURE_NAMES[int(np.argmax(zz))]
    # TTL accuracy
    errs, rels, ticks = [], [], 0
    for i in np.flatnonzero(r["tick"] & np.isfinite(r["ttl"]))[:]:
        if i < on_i:
            continue
        f = int(r["ttl_f"][i]); sg = np.sign(r["e"][i, f])
        j = first(sg * r["e"][:, f] >= 6.0, i)
        if j is None or j <= i:
            continue
        pred = (r["ttl"][i]); actual = (t_h[j] - t_h[i])
        errs.append(pred - actual); rels.append((pred - actual) / actual); ticks += 1
    m["ttl_ticks"] = ticks
    m["ttl_median_abs_err_h"] = float(np.median(np.abs(errs))) if errs else None
    m["ttl_median_rel_err"] = float(np.median(rels)) if rels else None
    m["ttl_median_abs_rel_err"] = float(np.median(np.abs(rels))) if rels else None
    # alert active at step (F1)
    if name == "F1":
        k = int(round(30 * 3600 / win_s)); m["alert_active_at_30h_step"] = bool(alert_f[k - 1]) if k < n else None
    m["alert_events_after_onset"] = len(events(alert_f[on_i:]))
    m["max_health_drop"] = int(100 - r["health"][on_i:][st[on_i:] != STATE_CODE[IDLE]].min()) if (st[on_i:] != STATE_CODE[IDLE]).any() else None
    return m

def window_confusion(pred, truth, valid):
    p, t, v = pred[valid], truth[valid], valid[valid]
    tp = int((p & t).sum()); fp = int((p & ~t).sum()); fn = int((~p & t).sum()); tn = int((~p & ~t).sum())
    return dict(TP=tp, FP=fp, FN=fn, TN=tn)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--tune", action="store_true")
    ap.add_argument("--fast", action="store_true", help="1 window/min, scaled counts (iteration only)")
    ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--zclip", type=float, default=0.0, help="proposed fix: clip |z| before EWMA (0 = spec-literal)")
    a = ap.parse_args()
    seed = a.seed if a.seed is not None else (TUNE_SEED if a.tune else FINAL_SEED)
    k = 6 if a.fast else 1
    tag = ("tune" if a.tune else "final") + ("_fast" if a.fast else "") + (f"_clip{a.zclip:g}" if a.zclip > 0 else "")
    outdir = OUT if tag == "final" else os.path.join(OUT, tag); os.makedirs(outdir, exist_ok=True)
    cfg = fm.FanConfig(win_s=10.0 * k)
    dcfg = DetectorConfig.production().scaled(k) if k > 1 else DetectorConfig.production()
    if a.zclip > 0:
        from dataclasses import replace as _rp
        dcfg = _rp(dcfg, z_clip_ewma=a.zclip)
    W = cfg.win_s
    t_all = time.time()
    n_main = int(120 * 3600 / W)
    n_learn = dcfg.learn_windows
    print(f"[{tag}] seed={seed} windows main={n_main} learn={n_learn}", flush=True)
    p, st_end = fm.trajectory(cfg, fm.FanState(), n_main, 0.0, None, seed, 0)
    F = extract(cfg, p, seed, 0, a.procs)
    print(f"  main features {time.time()-t_all:.0f}s", flush=True)
    det = Detector(dcfg)
    rm = run_detector(det, F)
    fx_main = fixed_alarm(F)
    print(f"  main detector {time.time()-t_all:.0f}s", flush=True)
    t_end_h = (np.arange(n_main) + 1) * W / 3600.0
    res = {"seed": seed, "tag": tag, "tuning_seed": TUNE_SEED, "final_seed": FINAL_SEED,
           "win_s": W, "detector_cfg": dcfg.__dict__ | {}, "fixed_rules": FIXED_RULES}
    # ---------------- baseline vs exact ----------------
    learn_valid = (rm["state"][:n_main] != STATE_CODE[IDLE])
    first_learn = np.flatnonzero(learn_valid)[:n_learn]
    Fl = F[first_learn]
    m_ex = np.median(Fl, 0); mad_ex = np.median(np.abs(Fl - m_ex), 0)
    m_h, s_h = det.baseline()
    s_ex = np.maximum(1.4826 * mad_ex, 1e-12)
    bl = []
    for i, n_ in enumerate(ft.FEATURE_NAMES):
        clip_lo = float((Fl[:, i] < det.lo[i]).mean()); clip_hi = float((Fl[:, i] > det.hi[i]).mean())
        bl.append(dict(name=n_, median_hist=float(m_h[i]), median_exact=float(m_ex[i]),
                       scale_hist=float(s_h[i]), scale_exact=float(max(s_ex[i], 0)),
                       dmedian_over_s=float(abs(m_h[i] - m_ex[i]) / max(s_h[i], 1e-12)),
                       clipped_frac=clip_lo + clip_hi))
    res["baseline"] = bl
    res["baseline_median_within_0p1s"] = bool(all(b["dmedian_over_s"] <= 0.1 for b in bl))
    np.savez_compressed(os.path.join(outdir, "main.npz"), F=F.astype(np.float32), t_end_h=t_end_h,
                        fixed=fx_main, m_ex=m_ex, mad_ex=mad_ex, m_h=m_h, s_h=s_h,
                        hist=det.hist, lo=det.lo, hi=det.hi, **rm)
    # ---------------- holdout ----------------
    ho = slice(n_learn, n_main)
    hd = (rm["state"][ho] != STATE_CODE[IDLE])
    days = (n_main - n_learn) * W / 86400.0
    alert_f = rm["alert"][ho] & hd; drift_f = rm["drift"][ho] & hd; fx = fx_main[ho]
    res["holdout"] = dict(hours=days * 24, idle_windows=int((~hd).sum()),
                          alert_windows=int(alert_f.sum()), alert_events=len(events(alert_f)),
                          drift_windows=int(drift_f.sum()), drift_events=len(events(drift_f)),
                          fixed_alarm_windows=int(fx.sum()), fixed_alarm_events=len(events(fx)),
                          alert_per_day=len(events(alert_f)) / days, drift_per_day=len(events(drift_f)) / days,
                          fixed_per_day=len(events(fx)) / days,
                          min_health=int(rm["health"][ho][hd].min()), median_health=float(np.median(rm["health"][ho][hd])),
                          max_abs_z=float(np.abs(rm["z"][ho][hd]).max()))
    # ablation: spec-literal IDLE vib gate 0.005 g
    d2 = Detector(replace(dcfg, idle_vib_g=0.005)); r2 = run_detector(d2, F)
    h2 = slice(n_learn, n_main); v2 = r2["state"][h2] != STATE_CODE[IDLE]
    res["holdout_ablation_idle_vib_0p005"] = dict(
        alert_events=len(events(r2["alert"][h2] & v2)), drift_events=len(events(r2["drift"][h2] & v2)),
        idle_windows=int((~v2).sum()))
    d3 = Detector(replace(dcfg, idle_vib_g=0.005, temp_range_floor_c=0.0)); r3 = run_detector(d3, F)
    v3 = r3["state"][h2] != STATE_CODE[IDLE]
    res["holdout_ablation_spec_literal"] = dict(
        alert_events=len(events(r3["alert"][h2] & v3)), drift_events=len(events(r3["drift"][h2] & v3)),
        drift_windows=int((r3["drift"][h2] & v3).sum()), idle_windows=int((~v3).sum()),
        temp_motor_scale=float(d3.s[ft.IDX["temp_motor_c"]]))
    d4 = Detector(replace(dcfg, temp_range_floor_c=0.0)); r4 = run_detector(d4, F)
    v4 = r4["state"][h2] != STATE_CODE[IDLE]
    res["holdout_ablation_temp_range_spec"] = dict(
        alert_events=len(events(r4["alert"][h2] & v4)), drift_events=len(events(r4["drift"][h2] & v4)),
        drift_windows=int((r4["drift"][h2] & v4).sum()))
    print(f"  holdout: {res['holdout']}", flush=True)
    # ---------------- scenarios ----------------
    n_sc = int(SCEN_H * 3600 / W)
    t0 = n_main * W
    t_h = (np.arange(n_sc) + 1) * W / 3600.0
    allm, conf_ours, conf_fixed = [], dict(TP=0, FP=0, FN=0, TN=0), dict(TP=0, FP=0, FN=0, TN=0)
    # healthy exposure from holdout
    pr_o = (rm["alert"] | rm["drift"])[ho] & hd
    for c_, pr in ((conf_ours, pr_o), (conf_fixed, fx)):
        c_["FP"] += int(pr.sum()); c_["TN"] += int((~pr & hd).sum() if pr is pr_o else (~pr[hd]).sum())
    scen_res = {}
    for si, name in enumerate(SCEN):
        ts = time.time()
        seg = 1 + si
        pp, _ = fm.trajectory(cfg, st_end, n_sc, t0, name, seed, seg)
        Fs = extract(cfg, pp, seed, seg, a.procs)
        d = copy.deepcopy(det)
        r = run_detector(d, Fs)
        fxs = fixed_alarm(Fs)
        truth = pp["truth"] > 0.5
        met = scenario_metrics(name, Fs, r, fxs, t_h, W, ONSET_H, truth)
        scen_res[name] = met
        np.savez_compressed(os.path.join(outdir, f"scen_{name}.npz"), F=Fs.astype(np.float32), t_end_h=t_h,
                            fixed=fxs, truth=truth, amb=pp["amb"], **r)
        # window-level confusion (exclude IDLE; F4 ignore 10 min grace after the event)
        valid = r["state"] != STATE_CODE[IDLE]
        if name == "F4":
            on_i = int(ONSET_H * 3600 / W); g0 = on_i + int(30 / W); g1 = g0 + int(600 / W)
            valid[g0:g1] = False
        po = r["alert"] | r["drift"]
        for c_, pr in ((conf_ours, po), (conf_fixed, fxs)):
            cc = window_confusion(pr, truth, valid)
            for kk in cc: c_[kk] += cc[kk]
        print(f"  {name}: {time.time()-ts:.0f}s  drift={met['first_drift_s']} alert={met['first_alert_s']} "
              f"fixed={met['first_fixed_alarm_s']} hint={met['hint']}", flush=True)
    res["scenarios"] = scen_res
    res["window_confusion"] = dict(ours=conf_ours, fixed=conf_fixed)
    # pooled healthy exposure (holdout + 6 h pre-onset of each scenario)
    pre_h = len(SCEN) * ONSET_H + days * 24
    pre_alert = sum(scen_res[s]["pre_onset_alert_windows"] > 0 for s in SCEN)
    res["pooled_healthy_hours"] = pre_h
    res["pre_onset_scenarios_with_alert_windows"] = int(pre_alert)
    res["pre_onset_scenarios_with_fixed_alarm"] = int(sum(scen_res[s]["pre_onset_fixed_alarm_windows"] > 0 for s in SCEN))
    # attribution confusion
    att = {}
    for s, tr in TRUTH_HINT.items():
        att[s] = dict(truth=tr, predicted=scen_res[s]["hint"])
    res["attribution"] = att
    res["attribution_correct"] = int(sum(v["truth"] == v["predicted"] for v in att.values())); res["attribution_n"] = len(att)
    # detection summary
    fs = [s for s in SCEN if s != "N1"]
    res["detection_rate_ours"] = float(np.mean([scen_res[s]["detected"] for s in fs]))
    res["detection_rate_fixed"] = float(np.mean([scen_res[s]["detected_fixed"] for s in fs]))
    # ---------------- demo-config run ----------------
    if not a.fast:
        dd = DetectorConfig.demo()
        if a.zclip > 0:
            dd = replace(dd, z_clip_ewma=a.zclip)
        pdm, _ = fm.trajectory(cfg, fm.FanState(), 720, 0.0, "F1s", seed, 99, scen_t0=3600.0 - 6 * 3600.0)
        Fd = extract(cfg, pdm, seed, 99, a.procs); detd = Detector(dd); rd = run_detector(detd, Fd)
        td = (np.arange(720) + 1) * 10.0 / 3600.0
        md = scenario_metrics("DEMO", Fd, rd, fixed_alarm(Fd), td, 10.0, 1.0, pdm["truth"] > 0.5)
        res["demo_run"] = md | {"learn_windows": dd.learn_windows, "learn_minutes": dd.learn_windows * 10 / 60}
        np.savez_compressed(os.path.join(outdir, "scen_DEMO.npz"), F=Fd.astype(np.float32), t_end_h=td,
                            fixed=fixed_alarm(Fd), truth=pdm["truth"] > 0.5, amb=pdm["amb"], **rd)
        print("  demo:", {kk: md[kk] for kk in ("first_drift_s", "first_alert_s", "pre_onset_alert_windows")}, flush=True)
    # ---------------- golden vectors (S7 unit tests) ----------------
    if tag == "final":
        gv = []
        for j, wi in enumerate([100, 5000, 20000, 30000, 40000]):
            v, mic, cur, tm, td_ = fm.render_window(cfg, p, wi, seed, 0)
            gv.append(dict(window=wi, vib_counts_int16_xyz=v.tolist(), mic_counts_int32=mic.tolist(),
                           cur_counts_adc=cur.tolist(), t_motor_c=tm, t_die_c=td_,
                           expected=dict(zip(ft.FEATURE_NAMES, map(float, F[wi])))))
        json.dump(dict(note="SYNTHETIC golden vectors; features per sim/features.py; units per BUILD_PLAN 2.8",
                       feature_names=ft.FEATURE_NAMES, vectors=gv), open(os.path.join(OUT, "golden_vectors.json"), "w"))
    res["runtime_s"] = time.time() - t_all
    json.dump(res, open(os.path.join(outdir, "results.json"), "w"), indent=1, default=float)
    print(f"done {res['runtime_s']:.0f}s -> {outdir}/results.json", flush=True)

if __name__ == "__main__":
    main()
