"""Synthetic table-fan signal generator (BUILD_PLAN S4).  ALL DATA IS SYNTHETIC.

Two stages:
  1. trajectory(): slow state per 10 s window (speed OU wander, mains walk,
     ambient/motor/board temperature, nuisances, fault modifiers) -> dict of arrays.
  2. render_window(): raw sensor snippets for one window (MPU-6050 counts, mic
     24-bit counts, CT ADC counts, DS18B20/MPU temperatures), seeded per window.
Every random draw uses numpy SeedSequence keyed on (seed, segment, window) so
results do not depend on chunking / process count.
"""
import copy
import math
from dataclasses import dataclass, field
import numpy as np
from features import (FS_VIB, FS_MIC, FS_CUR, VIB_LSB_PER_G, MIC_FS, ADC_FS_V,
                      ADC_MAX, CT_RATIO, BURDEN_OHM)

NV, NM, NC = 2048, 8192, 4096          # snippet lengths (simulation shortcut)
VIB_OFF, MIC_OFF, CUR_OFF = 3.976, 4.744, 4.488   # snippet start in window (s)


@dataclass
class FanConfig:
    win_s: float = 10.0
    start_hour: float = 6.0
    rot0: float = 20.0
    rot_sigma: float = 0.1
    rot_theta_s: float = 300.0
    a1: float = 0.020
    a2: float = 0.004
    a3: float = 0.006            # blade-pass vibration at 3x
    a100: float = 0.003          # magnetic 100 Hz
    a456: float = 0.002          # healthy 4x..6x (spec silent; chosen)
    noise_g: float = 6.5e-3      # per axis rms after DLPF
    dlpf_hz: float = 260.0
    amp_jitter: float = 0.05
    snd_pink_db: float = 60.0
    snd_tone_db: float = 55.0
    snd_hum_db: float = 45.0
    self_noise_db: float = 29.0
    snd_jitter_db: float = 0.5
    cur_a: float = 0.25
    h3: float = 0.05
    h5: float = 0.02
    h7: float = 0.01
    mains_sigma: float = 0.015
    mains_theta_s: float = 3600.0
    amb_mean: float = 28.0
    amb_amp: float = 3.0
    motor_rise: float = 15.0
    tau_motor_s: float = 1800.0
    board_rise: float = 4.0
    events_per_h: float = 5.0
    taps_per_day: float = 2.0
    off_per_day: float = 1.0
    off_dur_s: tuple = (60.0, 90.0)   # "brief" power-off (spec silent on length)


# fixed axis directions per vibration component (unit vectors), seeded once
_wrng = np.random.default_rng(7)
def _unit(v):
    return v / np.linalg.norm(v)
COMP_W = np.array([_unit(np.abs(_wrng.normal(size=3)) + 0.15) for _ in range(8)])
COMP_W[0] = _unit(np.array([0.80, 0.55, 0.25]))      # 1x mostly horizontal
W_IMP = _unit(np.array([0.5, 0.5, 0.7]))


def dlpf_mag(f, fc=260.0):
    return 1.0 / np.sqrt(1.0 + (np.asarray(f) / fc) ** 4)


def _norm_H(H, n):
    """Scale rfft filter H so that filtered unit white noise has unit variance."""
    full = (abs(H[0]) ** 2 + abs(H[-1]) ** 2 + 2 * np.sum(abs(H[1:-1]) ** 2)) / n
    return H / math.sqrt(full)


def colored(rng, shape, H):
    """Gaussian noise of unit variance with spectral magnitude shape H (normalised)."""
    n = shape[-1]
    w = rng.standard_normal(shape)
    return np.fft.irfft(np.fft.rfft(w, axis=-1) * H, n=n, axis=-1)


_fv = np.fft.rfftfreq(NV, 1 / FS_VIB)
H_VIB = _norm_H(dlpf_mag(_fv), NV)                                  # DLPF noise
H_VIB_HF = _norm_H(dlpf_mag(_fv) * ((_fv >= 120) & (_fv <= 450)), NV)
_fm = np.fft.rfftfreq(NM, 1 / FS_MIC)
_pink = np.where(_fm >= 20.0, 1.0 / np.sqrt(np.maximum(_fm, 1.0)), 0.0)
H_PINK = _norm_H(_pink, NM)
HI_MASK = (_fm >= 2000.0) & (_fm <= 8000.0)
T_VIB = np.arange(NV) / FS_VIB
T_MIC = np.arange(NM) / FS_MIC
T_CUR = np.arange(NC) / FS_CUR


# ----------------------------------------------------------------- faults ---
@dataclass
class Mods:
    a1_mult: float = 1.0
    h_mult: float = 1.0
    imp_g: float = 0.0
    hf_g: float = 0.0
    snd_hi_db: float = 0.0
    jolt_g: float = 0.0
    cur_mult: float = 1.0
    rise_target: float = 0.0
    speed: float = 1.0
    truth: bool = False          # fault physically active (for confusion matrices)


H = 3600.0
def fault_mods(name, t):
    """Modifiers at time t seconds after scenario start (onset at 6 h)."""
    m = Mods()
    if name is None or name == "HEALTHY":
        return m
    x = t - 6 * H
    if x < 0 and name != "F1":
        return m
    if name == "F1":                       # imbalance ramp +150 %/24 h, +100 % step at 30 h
        if x >= 0:
            m.truth = True
            m.a1_mult = 1.0 + 1.5 * min(x / (24 * H), 1.0) + (1.0 if t >= 30 * H else 0.0)
    elif name == "F1s":                    # sudden-change variant: +100 % step at onset
        m.a1_mult, m.truth = 2.0, True
    elif name in ("F2", "F2b"):
        m.cur_mult = 1.08 if name == "F2" else 0.92
        m.rise_target, m.truth = 6.0, True
    elif name == "F3":
        p = min(x / (12 * H), 1.0)
        m.h_mult, m.imp_g, m.snd_hi_db, m.truth = 1 + 3 * p, 0.05 * p, 6.0 * p, True
    elif name == "F4":
        if x < 30.0:
            m.jolt_g, m.cur_mult, m.truth = 0.1, 1.5, True
    elif name == "F5":
        u = min(x / (30 * H), 1.0)
        frac = (math.exp(4 * u) - 1) / (math.exp(4) - 1)
        m.hf_g, m.snd_hi_db, m.truth = 0.010 * frac, 10.0 * frac, True
    elif name == "N1":                     # speed change 20 -> 23 Hz (NOT a fault)
        m.speed = 23.0 / 20.0
    return m


# ------------------------------------------------------------- trajectory ---
@dataclass
class FanState:
    rot_x: float = 0.0
    mains_x: float = 0.0
    t_motor: float = None
    rise_extra: float = 0.0


def trajectory(cfg, state, n, t0_s, fault, seed, seg_id, scen_t0=None):
    """Slow-state arrays for n windows starting at absolute time t0_s.
    scen_t0: absolute time at which the fault timeline starts (default t0_s)."""
    st = copy.deepcopy(state)
    rng = np.random.default_rng([seed, seg_id, 0])
    W = cfg.win_s
    t = t0_s + np.arange(n) * W
    scen_t0 = t0_s if scen_t0 is None else scen_t0
    # ---- nuisance schedule (absolute time, per segment) ----
    dur = n * W
    ev_n = rng.poisson(cfg.events_per_h * dur / 3600.0)
    ev_t = np.sort(rng.uniform(t0_s, t0_s + dur, ev_n))
    ev_d = rng.uniform(1.0, 5.0, ev_n)
    ev_l = rng.uniform(70.0, 80.0, ev_n)
    tap_n = rng.poisson(cfg.taps_per_day * dur / 86400.0)
    tap_w = rng.integers(0, n, tap_n)
    off_n = rng.poisson(cfg.off_per_day * dur / 86400.0)
    off_t = rng.uniform(t0_s, max(t0_s + dur - 200.0, t0_s + 1.0), off_n)
    off_d = rng.uniform(cfg.off_dur_s[0], cfg.off_dur_s[1], off_n)
    on = np.ones(n, bool)
    mid = t + W / 2
    for a, d in zip(off_t, off_d):
        on &= ~((mid >= a) & (mid < a + d))
    ev_db = np.zeros(n); ev_a = np.zeros(n); ev_b = np.zeros(n)
    for a, d, l in zip(ev_t, ev_d, ev_l):   # overlap with the mic snippet slice
        i = int((a - t0_s) // W)
        for j in (i - 1, i, i + 1, i + 2):
            if 0 <= j < n:
                s0, s1 = t[j] + MIC_OFF, t[j] + MIC_OFF + NM / FS_MIC
                lo, hi = max(a, s0), min(a + d, s1)
                if hi > lo and (hi - lo) > (ev_b[j] - ev_a[j]):
                    ev_db[j], ev_a[j], ev_b[j] = l, lo - s0, hi - s0
    tap_amp = np.zeros(n); tap_pos = np.zeros(n)
    for w in tap_w:
        tap_amp[w] = 0.5
        tap_pos[w] = rng.uniform(0.2, NV / FS_VIB - 0.2)
    # ---- slow state loop ----
    keys = ["rot", "mains", "amb", "t_motor", "t_board", "a1m", "hm", "imp", "hf",
            "shi", "jolt", "curm", "speed", "truth"]
    out = {k: np.zeros(n) for k in keys}
    th_r, th_m = cfg.rot_theta_s, cfg.mains_theta_s
    ar, am = math.exp(-W / th_r), math.exp(-W / th_m)
    sr = cfg.rot_sigma * math.sqrt(1 - ar ** 2)
    sm = cfg.mains_sigma * math.sqrt(1 - am ** 2)
    kmot, kex = 1 - math.exp(-W / cfg.tau_motor_s), 1 - math.exp(-W / 2400.0)
    zr, zm = rng.standard_normal(n), rng.standard_normal(n)
    for i in range(n):
        ti = t[i]
        hour = (cfg.start_hour + ti / 3600.0) % 24.0
        amb = cfg.amb_mean + cfg.amb_amp * math.sin(2 * math.pi * (hour - 9.0) / 24.0)
        m = fault_mods(fault, ti - scen_t0)
        if st.t_motor is None:
            st.t_motor = amb + cfg.motor_rise
        st.rot_x = ar * st.rot_x + sr * zr[i]
        st.mains_x = am * st.mains_x + sm * zm[i]
        st.rise_extra += (m.rise_target - st.rise_extra) * kex
        r = m.speed
        tgt = amb + ((cfg.motor_rise * r * r + st.rise_extra) if on[i] else 0.0)
        st.t_motor += (tgt - st.t_motor) * kmot
        o = out
        o["rot"][i] = cfg.rot0 * r + st.rot_x
        o["mains"][i] = 1.0 + st.mains_x
        o["amb"][i] = amb
        o["t_motor"][i] = st.t_motor
        o["t_board"][i] = amb + cfg.board_rise
        o["a1m"][i], o["hm"][i], o["imp"][i], o["hf"][i] = m.a1_mult, m.h_mult, m.imp_g, m.hf_g
        o["shi"][i], o["jolt"][i], o["curm"][i] = m.snd_hi_db, m.jolt_g, m.cur_mult
        o["speed"][i], o["truth"][i] = r, float(m.truth)
    out.update(t=t, on=on.astype(float), ev_db=ev_db, ev_a=ev_a, ev_b=ev_b,
               tap_amp=tap_amp, tap_pos=tap_pos)
    out["seed_key"] = np.full(n, seg_id)
    return out, st


# ----------------------------------------------------------------- render ---
def render_window(cfg, p, i, seed, seg_id):
    """Raw snippets of window i of trajectory dict p.  Returns
    (vib int16 (NV,3), mic int32 (NM,), cur int16 (NC,), t_motor_meas, t_die_meas)."""
    rng = np.random.default_rng([seed, seg_id, 1, i])
    on = p["on"][i] > 0.5
    rot, spd = p["rot"][i], p["speed"][i]
    lj = lambda: math.exp(cfg.amp_jitter * rng.standard_normal())
    # ---------------- vibration ----------------
    v2 = spd ** 2 * p["mains"][i] ** 0.0
    hm = p["hm"][i]
    freqs = np.array([rot, 2 * rot, 3 * rot, 4 * rot, 5 * rot, 6 * rot, 100.0])
    base = np.array([cfg.a1 * p["a1m"][i], cfg.a2 * hm, cfg.a3 * hm, cfg.a456 * hm,
                     cfg.a456 * hm, cfg.a456 * hm, cfg.a100])
    amps = base * v2 * np.array([lj() for _ in range(7)]) * dlpf_mag(freqs) * on
    Wc = COMP_W[[0, 1, 2, 3, 4, 5, 6]]
    ph = rng.uniform(0, 2 * np.pi, 7)
    S = np.sin(2 * np.pi * T_VIB[:, None] * freqs[None, :] + ph[None, :]) * math.sqrt(2)
    sig = S @ (Wc * amps[:, None])
    noise = cfg.noise_g * colored(rng, (3, NV), H_VIB).T
    sig = sig + noise
    if on and p["imp"][i] > 0:
        per = 1.0 / rot
        for tp in np.arange(rng.uniform(0, per), NV / FS_VIB, per):
            j0 = int(math.ceil(tp * FS_VIB))
            for j in range(j0, min(j0 + 3, NV)):
                tau = j / FS_VIB - tp
                if 0 <= tau < 0.003:
                    sig[j] += p["imp"][i] * math.sin(math.pi * tau / 0.003) * W_IMP
    if on and p["hf"][i] > 0:
        hfn = colored(rng, (3, NV), H_VIB_HF).T * (p["hf"][i] / math.sqrt(3))
        P = 1.0 / (3.5 * rot)
        env = np.exp(-((T_VIB - rng.uniform(0, P)) % P) / 0.003)
        env /= math.sqrt(np.mean(env ** 2))
        sig += hfn * env[:, None]
    if on and p["jolt"][i] > 0:
        sig += colored(rng, (3, NV), H_VIB).T * (p["jolt"][i] / math.sqrt(3))
    if p["tap_amp"][i] > 0:
        tau = T_VIB - p["tap_pos"][i]
        d = np.where(tau >= 0, np.exp(-np.maximum(tau, 0) / 0.015) *
                     np.sin(2 * np.pi * 120.0 * np.maximum(tau, 0)), 0.0) * p["tap_amp"][i]
        sig += d[:, None] * np.array([0.4, 0.4, 1.0])[None, :]
    sig[:, 2] += 1.0                                   # gravity (removed in features)
    vib = np.clip(np.rint(sig * VIB_LSB_PER_G), -32768, 32767).astype(np.int16)
    # ---------------- sound ----------------
    sdb = 50.0 * math.log10(spd) + cfg.snd_jitter_db * rng.standard_normal()
    mic = np.zeros(NM)
    lin = lambda db: 10 ** ((db - 120.0) / 20.0)
    if on:
        Hh = H_PINK * np.where(HI_MASK, 10 ** (p["shi"][i] / 20.0), 1.0)
        mic += lin(cfg.snd_pink_db + sdb) * colored(rng, (NM,), Hh)
        phs = rng.uniform(0, 2 * np.pi, 2)
        mic += lin(cfg.snd_tone_db + sdb) * math.sqrt(2) * np.sin(2 * np.pi * 3 * rot * T_MIC + phs[0])
        mic += lin(cfg.snd_hum_db) * math.sqrt(2) * np.sin(2 * np.pi * 100.0 * T_MIC + phs[1])
    mic += lin(cfg.self_noise_db) * rng.standard_normal(NM)
    if p["ev_db"][i] > 0:
        a, b = p["ev_a"][i], p["ev_b"][i]
        g = np.clip((T_MIC - a) / 0.005, 0, 1) * np.clip((b - T_MIC) / 0.005, 0, 1)
        mic += lin(p["ev_db"][i]) * g * colored(rng, (NM,), H_PINK)
    micc = np.clip(np.rint(mic * MIC_FS), -MIC_FS, MIC_FS - 1).astype(np.int32)
    # ---------------- current ----------------
    fm = 50.0 + 0.03 * rng.standard_normal()
    irms = cfg.cur_a * p["mains"][i] * p["curm"][i] * spd * (1 + 0.003 * rng.standard_normal()) * on
    hh = [cfg.h3 * lj(), cfg.h5 * lj(), cfg.h7 * lj()]
    ph0 = rng.uniform(0, 2 * np.pi)
    w0 = 2 * np.pi * fm * T_CUR + ph0
    cur_i = np.sin(w0) + hh[0] * np.sin(3 * w0 + 0.8) + hh[1] * np.sin(5 * w0 + 1.9) + hh[2] * np.sin(7 * w0 + 2.6)
    cur_i *= irms * math.sqrt(2) / math.sqrt(1 + 0 * 1.0)      # fundamental rms = irms
    volts = 1.65 + cur_i / CT_RATIO * BURDEN_OHM
    counts = np.rint(volts / ADC_FS_V * ADC_MAX + 2.0 * rng.standard_normal(NC))
    cur = np.clip(counts, 0, ADC_MAX).astype(np.int16)
    # ---------------- temperatures ----------------
    tm = round((p["t_motor"][i] + 0.03 * rng.standard_normal()) / 0.0625) * 0.0625
    td = round((p["t_board"][i] + 0.05 * rng.standard_normal()) * 340.0) / 340.0
    return vib, micc, cur, tm, td
