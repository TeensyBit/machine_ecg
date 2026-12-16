"""Generate sim/README.md from the result files so the numbers always match."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); OUT = os.path.join(HERE, "out")
J = lambda *p: json.load(open(os.path.join(OUT, *p)))
R = J("results.json"); R2 = J("final_clip10", "results.json"); T = J("tune", "results.json") if os.path.exists(os.path.join(OUT, "tune", "results.json")) else None
SP = J("spice_results.json"); CC = J("circuit_checks.json"); PB = J("power_budget.json")

def tm(s):
    if s is None: return "missed"
    s = float(s)
    return f"{s:.0f} s" if abs(s) < 600 else (f"{s/60:.0f} min" if abs(s) < 7200 else f"{s/3600:.1f} h")
def ok(b): return "PASS" if b else "FAIL"

def checks(r):
    sc = r["scenarios"]; ho = r["holdout"]; c = []
    c.append(("Holdout: 0 ALERT and <= 1 DRIFT per 48 h", ho["alert_events"] == 0 and ho["drift_events"] <= 1, f"ALERT {ho['alert_events']}, DRIFT {ho['drift_events']}"))
    c.append(("F1 step (F1s): ALERT within 60 s", sc["F1s"]["first_alert_s"] is not None and sc["F1s"]["first_alert_s"] <= 60, tm(sc["F1s"]["first_alert_s"])))
    c.append(("F4 jolt: ALERT within 60 s", sc["F4"]["first_alert_s"] is not None and sc["F4"]["first_alert_s"] <= 60, tm(sc["F4"]["first_alert_s"])))
    for s in ("F1", "F5"):
        c.append((f"{s}: DRIFT before any EWMA reaches 6 (positive lead)", bool(sc[s]["drift_before_ewma6"]), f"DRIFT {tm(sc[s]['first_drift_s'])}, EWMA 6 at {tm(sc[s]['ewma6_s'])}"))
    d2 = [x for x in (sc["F2"]["first_drift_s"], sc["F2"]["first_alert_s"]) if x is not None]
    c.append(("F2 detected within 2 h", bool(d2) and min(d2) <= 7200, tm(min(d2) if d2 else None)))
    n1 = sc["N1"]
    c.append(("N1: banner shown, no fault ALERT/DRIFT", n1["mode_banner_s"] is not None and n1["first_alert_s"] is None and n1["first_drift_s"] is None, f"banner after {tm(n1['mode_banner_s'])}"))
    c.append(("Histogram median within 0.1 s of exact median", r["baseline_median_within_0p1s"], f"max {max(b['dmedian_over_s'] for b in r['baseline']):.3f} s"))
    return c

lines = []
A = lines.append
A("# machine_ecg simulation (Workstream S4)\n")
A("> **ALL DATA IN THIS FOLDER IS SYNTHETIC.** No fan, sensor or PCB was measured. Every signal is produced by `fan_model.py` from the assumptions in `docs/BUILD_PLAN.md` section S4. See \"What this does and does not prove\" below.\n")
A("## Run it\n")
A("```\npython3.13 -I /Users/admin/machine_ecg/sim/run_all.py      # about 8 min on 8 cores; writes sim/out/*, images/sim_*.png, images/spice_*.png, images/power_budget.png, this README\n```\n")
A(f"Single steps: `run_scenarios.py [--seed N] [--tune] [--fast] [--zclip 10]`, `plots.py`, `spice/run_spice.py`, `circuit_checks.py`, `power_budget.py`. "
  f"`--fast` uses 1 window/min for quick iteration (not used for any number below). Randomness is seeded with numpy `SeedSequence([seed, segment, window])`, so results do not depend on process count. "
  f"**Tuning seed {R['tuning_seed']}** was used for all debugging and for the three deviations below. **Final seed {R['final_seed']}** produced every number in this file; no parameter was changed after seeing it.\n")
A("## Files\n")
A("| File | Role |\n|---|---|\n| `features.py` | reference implementation of the 19 features (raw counts in, numpy only, frame based) |\n| `detector.py` | the detector, implemented once (production and demo parameter sets); the firmware mirrors this file |\n| `fan_model.py` | synthetic fan generator: MPU-6050 (1 kHz, 260 Hz DLPF, 400 ug/rtHz noise, int16), ICS-43434 (16 kHz, 24 bit), CT + ADC (12 bit, 2 LSB noise, clipping), DS18B20/MPU temperatures, day/night, nuisances, faults F1-F5, N1 |\n| `run_scenarios.py` | 72 h learning + 48 h holdout + 8 scenarios of 36 h forked from the learned state + demo-config run; fixed-threshold comparator; metrics |\n| `plots.py`, `make_readme.py`, `run_all.py` | plots, this file, single command |\n| `circuit_checks.py`, `power_budget.py`, `spice/` | analytic circuit checks, power budget, SPICE netlists and runner |\n| `out/results.json` | primary results; `out/final_clip10/results.json` proposed variant; `out/tune/` tuning-seed run; `out/golden_vectors.json` 5 raw windows + expected features for S7 |\n")
A("## Detector variants evaluated\n")
A("The spec was implemented literally except for two changes that were needed because the spec cannot work as written (both found on the tuning seed, both reversible with one config field):\n")
A("1. **IDLE vibration gate 0.015 g instead of 0.005 g** (`idle_vib_g`). The MPU-6050 noise gives `vib_rms_g` about 0.011 g even with the fan off, so 0.005 g can never be met and a power-off would not be IDLE.\n"
  "2. **Histogram range floor 1.0 C for the two temperature features** (`temp_range_floor_c`; the scale floor stays 0.2 C). The 1 h exact buffer sets the range to +-12 s0; with the 0.2 C floor that is +-2.4 C, but the diurnal swing is +-3 C, so 46 % of `temp_motor_c` samples were clipped, the MAD collapsed (0.59 C vs 3.06 C exact) and the holdout raised false DRIFT for hours.\n")
A("A third problem remains in the spec-literal EWMA and is **reported, not silently fixed**: `z` is unbounded, so one tap or one sound event (kurtosis z about 1400) adds `z/360` to the EWMA, which exceeds 3 and trips DRIFT for about 20 min. A proposed fix, clipping `|z|` at 10 before the EWMA (`z_clip_ewma`), is run as a separate variant. The PRIMARY columns below are spec-literal (plus deviations 1 and 2); the CLIP columns add the proposal. The planner decides which one the firmware gets.\n")
A("Other clarifications where the spec was silent (simplest option taken): band powers integrate the PSD with fractional bin overlap (a plain in-band-bin rule flips by one bin when `rot_hz` wanders 0.1 Hz); baseline frozen after learning; IDLE windows are skipped entirely; ALERT counting and DRIFT are inhibited from the first window with `|rot_hz - m_rot| > 1.5 Hz` (otherwise ALERT fires during the 6-window banner confirmation), and EWMA is frozen while the banner shows; slope needs >= 6 ring samples; TTL is reported only for features meeting the DRIFT cond-2 prerequisites; healthy 4x-6x vibration 0.002 g; power-off lasts 60-90 s (long enough power-offs make `temp_rise` leave its baseline for an hour, and the spec gives no length); taps 0.5 g, 120 Hz, tau 15 ms; sound events only count when they overlap the 0.512 s mic snippet; N1 scales vibration with speed^2, sound by 50 log10(ratio), current with ratio, motor temperature rise with ratio^2; F1 step adds 100 % of the baseline 1x amplitude on top of the ramp; F1s (step only) was added to measure sudden-change latency because the F1 ramp is already in ALERT at 30 h; F2b is the -8 % current variant with the same +6 C rise. The mic and current features use one snippet per window (spec shortcut).\n")
A("## Results (final seed, all synthetic)\n")
ho, ho2 = R["holdout"], R2["holdout"]
A("### False alarms in the healthy 48 h holdout (after 72 h of learning)\n")
A("| Detector | ALERT events | DRIFT events | per day (ALERT / DRIFT) |\n|---|---|---|---|")
A(f"| Fixed threshold (vib>0.05 g, I>0.35 A, T>50 C, snd>-30 dBFS) | {ho['fixed_alarm_events']} | n/a | {ho['fixed_per_day']:.1f} |")
A(f"| PRIMARY (spec-literal EWMA) | {ho['alert_events']} | {ho['drift_events']} | {ho['alert_per_day']:.1f} / {ho['drift_per_day']:.1f} |")
A(f"| CLIP variant (|z|<=10 before EWMA) | {ho2['alert_events']} | {ho2['drift_events']} | {ho2['alert_per_day']:.1f} / {ho2['drift_per_day']:.1f} |")
a1, a2, a3 = R["holdout_ablation_spec_literal"], R["holdout_ablation_idle_vib_0p005"], R["holdout_ablation_temp_range_spec"]
A(f"| ablation: fully spec-literal (idle 0.005 g, no temp range floor) | {a1['alert_events']} | {a1['drift_events']} | |\n| ablation: only idle gate at spec 0.005 g | {a2['alert_events']} | {a2['drift_events']} | |\n| ablation: only temp range floor removed | {a3['alert_events']} | {a3['drift_events']} | |\n")
A(f"Healthy exposure: {ho['hours']:.0f} h holdout, {ho['idle_windows']} windows IDLE (brief power-offs), median health {ho['median_health']:.0f}, minimum {ho['min_health']}. The pre-onset 6 h of the 8 scenarios add {R['pooled_healthy_hours']-ho['hours']:.0f} h healthy: {R['pre_onset_scenarios_with_alert_windows']} scenarios had ALERT windows (ours), {R['pre_onset_scenarios_with_fixed_alarm']} had a fixed-threshold alarm.\n")
A("### Detection per scenario (time after fault onset; onset = 6 h into each 36 h scenario)\n")
A("| Scenario | Ours first DRIFT | Ours first ALERT | Fixed first alarm | DRIFT before EWMA=6 | Lead DRIFT to ALERT | Attributed hint (truth) | CLIP: DRIFT / ALERT |\n|---|---|---|---|---|---|---|---|")
for s in ("F1", "F1s", "F2", "F2b", "F3", "F4", "F5", "N1"):
    m, m2 = R["scenarios"][s], R2["scenarios"][s]
    from run_scenarios import TRUTH_HINT
    lead = "n/a" if m["lead_vs_alert_h"] is None else f"{m['lead_vs_alert_h']:.1f} h"
    drb = "n/a" if m["drift_before_ewma6"] is None else ("yes" if m["drift_before_ewma6"] else "no")
    hint = f"{m['hint']} ({TRUTH_HINT.get(s, 'n/a')})" if m["hint"] else "none (banner)" if s == "N1" else "none"
    extra = f"; banner after {tm(m['mode_banner_s'])}" if s == "N1" else ""
    A(f"| {s} | {tm(m['first_drift_s'])} | {tm(m['first_alert_s'])} | {tm(m['first_fixed_alarm_s'])} | {drb} | {lead} | {hint}{extra} | {tm(m2['first_drift_s'])} / {tm(m2['first_alert_s'])} |")
A("")
FS = ["F1", "F1s", "F2", "F2b", "F3", "F4", "F5"]
fx_miss = [x for x in FS if R["scenarios"][x]["first_fixed_alarm_s"] is None]
fx_late = [x for x in FS if R["scenarios"][x]["first_fixed_alarm_s"] is not None and R["scenarios"][x]["first_fixed_alarm_s"] > 600 + (min([v for v in (R["scenarios"][x]["first_drift_s"], R["scenarios"][x]["first_alert_s"]) if v is not None] or [1e9]))]
A(f"Detection rate over the 7 fault scenarios (DRIFT or ALERT at any time): ours {R['detection_rate_ours']*100:.0f} %, fixed threshold {R['detection_rate_fixed']*100:.0f} %. Fixed threshold never alarmed on: {', '.join(fx_miss) or 'none'}; it alarmed later than our first detection (by more than 10 min) on: {', '.join(fx_late) or 'none'}. "
  f"N1 (speed change, not a fault): ours banner and no ALERT/DRIFT; the fixed threshold alarmed after {tm(R['scenarios']['N1']['first_fixed_alarm_s'])} (motor temperature above 50 C at the higher speed, a false alarm). "
  "F1's +100 % step at 30 h arrives when ALERT is already latched from the ramp, so sudden-change latency is measured on F1s.\n")
dm = R["demo_run"]
A(f"Demo configuration ({dm['learn_minutes']:.0f} min learning, TAU 30, TTL limit 2 h), then F1 step at 60 min: first ALERT {tm(dm['first_alert_s'])} after the step, DRIFT {tm(dm['first_drift_s'])}, false ALERT windows before the step: {dm['pre_onset_alert_windows']}.\n")
A("### Time-to-limit estimate (TTL) accuracy\n")
A("At every 10 min slope sample after onset, the predicted TTL of the reported feature is compared with the true time until that feature's EWMA reaches 6. Median absolute relative error:\n")
A("| Scenario | samples | median |error| (h) | median |relative error| |\n|---|---|---|---|")
for s in ("F1", "F3", "F5", "F2"):
    m = R["scenarios"][s]
    A(f"| {s} | {m['ttl_ticks']} | {'n/a' if m['ttl_median_abs_err_h'] is None else format(m['ttl_median_abs_err_h'], '.2f')} | {'n/a' if m['ttl_median_abs_rel_err'] is None else format(m['ttl_median_abs_rel_err']*100, '.0f') + ' %'} |")
A("\nTTL is a straight-line extrapolation: it is good for the linear ramp (F1) and poor for the exponential (F5) and saturating (F3) faults, and meaningless for steps (F1s, F2, F4).\n")
cf = R["window_confusion"]
A("### Window-level confusion (holdout + all 8 scenarios; IDLE and 10 min after the F4 jolt excluded)\n")
A("| | TP | FP | FN | TN | recall | false-positive rate |\n|---|---|---|---|---|---|---|")
for k, nm in (("ours", "Ours (DRIFT or ALERT)"), ("fixed", "Fixed threshold")):
    c = cf[k]; A(f"| {nm} | {c['TP']:,} | {c['FP']:,} | {c['FN']:,} | {c['TN']:,} | {c['TP']/(c['TP']+c['FN'])*100:.0f} % | {c['FP']/(c['FP']+c['TN'])*100:.1f} % |")
A(f"\nAttribution (top feature at first detection mapped to the hint of the plan): {R['attribution_correct']} of {R['attribution_n']} correct; this is only {R['attribution_n']} samples, not a statistic.\n")
A("### Acceptance checklist of the plan (no tuning to these)\n")
A("| Check | PRIMARY | detail | CLIP variant |\n|---|---|---|---|")
c1, c2 = checks(R), checks(R2)
for (n, p, d), (_, p2, d2_) in zip(c1, c2): A(f"| {n} | {ok(p)} | {d} | {ok(p2)} ({d2_}) |")
ct = SP["ct"]
A(f"| CT front end inside 0.15-3.10 V up to 0.9 A rms, clips above | {ok(ct['0.9']['within_0p15_3p10'] and not ct['1.2']['within_0p15_3p10'])} | 0.9 A: {ct['0.9']['v_min']:.2f}-{ct['0.9']['v_max']:.2f} V; 1.2 A: {ct['1.2']['v_min']:.2f}-{ct['1.2']['v_max']:.2f} V (SPICE) | |")
A(f"| Open-burden current into the GPIO < 1 mA | {ok(SP['open_burden']['pass_lt_1mA'])} | {SP['open_burden']['peak_gpio_current_mA']:.2f} mA (SPICE) | |")
A(f"| VMID settles to 1 % in < 0.3 s | {ok(SP['vmid']['pass_lt_0p3s'])} | {SP['vmid']['settle_1pct_s']*1e3:.0f} ms (SPICE); +20 % on C1 gives {CC['ct']['vmid_settle_with_pm20pct_C_s']*1e3:.0f} ms | |")
bz = SP["buzzer"]
A(f"| Buzzer MOSFET Vds < 0.1 V at 30 mA | {ok(all(v['pass_vds_lt_0p1V'] for v in bz.values()))} | {', '.join(f'{k}: {v['vds_on_at_30mA_mV']:.1f} mV' for k, v in bz.items())} (SPICE) | |\n")
A("### Circuit and power sanity\n")
A(f"SPICE ran through KiCad's bundled `libngspice` (ctypes; the `ngspice` CLI is not installed). CT front end: ADC pin swing {ct['0.1']['v_min']:.2f}-{ct['0.1']['v_max']:.2f} V at 0.1 A, {ct['0.3']['v_min']:.2f}-{ct['0.3']['v_max']:.2f} V at 0.3 A, {ct['0.9']['v_min']:.2f}-{ct['0.9']['v_max']:.2f} V at 0.9 A, 1.2 A clips (pin reaches {ct['1.2']['v_max']:.2f} V above the 3.10 V ADC range and dips to {ct['1.2']['v_min']:.2f} V, inside the ESD-diode limit, injection is negligible). One ADC count is {CC['ct']['lsb_primary_mA']:.2f} mA of primary current; 2 LSB noise adds {CC['ct']['noise_2lsb_added_to_0p25A_mA']:.2f} mA to a 0.25 A reading. Buzzer: flyback peak {bz['passive 42 ohm + 3 mH']['vds_peak_off_V']:.2f} V on the passive buzzer. "
  f"Power: the listed loads sum to {PB['sum_typ_mA']:.0f} mA typical (the plan quotes 165 mA, conservative) and {PB['sum_peak_mA']:.0f} mA if every peak coincides, {PB['margin_peak_pct']:.0f} % under the 900 mA LDO limit; the 600 mAh LiPo lasts {PB['lipo_h_at_sum']:.1f} h at {PB['sum_typ_mA']:.0f} mA or {PB['lipo_h_at_plan']:.1f} h at 165 mA. From 5 V USB the Glyph LDO dissipates about {PB['ldo_dissipation_typ_W_from_5V']:.2f} W typical and {PB['ldo_dissipation_peak_W_from_5V']:.2f} W peak, which is worth a thermal look. "
  f"Buses: MPU-6050 FIFO read every 50 ms moves {CC['buses']['i2c']['bytes_per_read']} B in {CC['buses']['i2c']['read_time_ms']:.1f} ms ({CC['buses']['i2c']['bus_occupancy_mpu_pct']:.0f} % of a 400 kHz bus; the 1024 B FIFO would fill in {CC['buses']['i2c']['fifo_fill_ms']:.0f} ms, {CC['buses']['i2c']['fifo_margin_x']:.1f}x margin); I2C rise time meets the 300 ns limit only with the parallel pull-ups (4.7 k alone: {CC['buses']['i2c_rise'][0]['rise_ns']:.0f} ns with an assumed 100 pF bus; the carrier pull-ups are DNP by default); I2S SCK {CC['buses']['i2s']['sck_period_ns']:.0f} ns is inside 303-2500 ns and the ESP32-S3 fractional divider reaches it to {CC['buses']['i2s']['fs_error_ppm']:.0f} ppm.\n")
A("## Plots (in `/Users/admin/machine_ecg/images/`)\n")
A("`sim_timeline_F1..F5.png`, `sim_timeline_N1.png`, `sim_timeline_demo.png`, `sim_holdout_health.png`, `sim_spectra.png`, `sim_detection_summary.png`, `sim_false_alarms.png`, `sim_baseline_hist.png`, `sim_confusion.png`, `sim_ttl_accuracy.png`, `spice_ct_frontend.png`, `spice_vmid_startup.png`, `spice_buzzer.png`, `power_budget.png`.\n")
A("## What this does and does not prove\n")
A("**It shows:** the detector as specified is internally consistent and runs end to end on 19 features computed from raw-count snippets; it learns a baseline from healthy data only, keeps false ALERTs at zero in a 48 h healthy synthetic holdout, flags a sudden fault within one persistence window (30 s), flags slow degradation (imbalance ramp, looseness, bearing) hours before any fixed limit, and does not call a speed change a fault. It also exposed three spec problems (idle gate below the sensor noise floor, histogram range vs the diurnal temperature swing, unbounded z feeding the EWMA) and quantifies the proposed fix. The circuit checks show the CT front end, bias settling, buzzer drive, bus timing and power budget are consistent with the datasheet numbers in the plan.\n")
A("**It does not show:** that a real table fan behaves like this model. Every amplitude (1x 0.020 g, noise, sound levels, current, fault sizes, temperature rises) is an assumption from the plan; the MPU-6050 noise is comparable to the assumed 1x signal, so real sensitivity to small imbalance is unknown until day-1 measurements. Nuisances are simple (a few kinds, independent of the fault). The sound events hit only one window each by construction. Faults are injected as smooth, parameterised changes, not physical failure modes; a single run per scenario gives no confidence intervals, and attribution is 6 samples. The fixed-threshold comparator uses the plan's limits, which were not tuned for this fan, so the comparison favours neither side strongly. SPICE uses idealised models (zener pair for the CT clamp, level-1 MOSFET) and no tolerances or mains noise. Nothing here is hardware-verified, ADC accuracy, I2C waveforms, firmware timing and thermal behaviour included.\n")
open(os.path.join(HERE, "README.md"), "w").write("\n".join(lines))
print("README written")
