# RANKING: machine_ecg scored on three axes

Stream S5, 16 Dec 2026. Scale 1-10, each axis is a weighted mean of the sub-criteria below. Numbers are in `docs/ranking.json`.

**Evidence status.** At scoring time `sim/`, `cad/`, `hardware/schematic`, `hardware/pcb` and `docs/bom.csv` did not exist yet (other streams run in parallel). Cells marked **pending evidence** are scored on the plan (`docs/BUILD_PLAN.md`) and name the file that should replace the guess. Re-score when those files appear. Nothing here has been run on hardware.

| Axis | Score | One-line reason |
|---|---|---|
| FEASIBILITY | **6.5 / 10** | parts and budget are fine; the schedule and an unchecked pinout are the risk |
| WORKING | **5.2 / 10** (5.15) | sound design, no results yet, no hardware yet |
| HOW WELL IT SOLVES THE PROBLEM | **7.0 / 10** (6.95) | all four modalities plus baseline, drift and alerts; weak for real CNC/PCB spindles |
| Mean of the three | 6.2 | |

## 1. FEASIBILITY: 6.5

| Sub-criterion | Weight | Score | Evidence / note |
|---|---|---|---|
| Parts available in the shop | 0.20 | 8 | Plan section 3: everything is a shop code except the SCT-013-000 CT, the fan and a coin cell. |
| Budget | 0.15 | 8 | Shop Rs 4,579 of 5,000; PCB about Rs 1,200 of 2,000; print about Rs 1,000 of 2,000. Outside parts (fan, CT, pigtail) are Rs 2,000-2,600 and outside every cap. Exact totals pending `docs/budget.csv`. |
| Schedule | 0.25 | 5 | Gerbers are due 17 Dec noon, the PCB upload portal was "not yet available", and fab turnaround is unknown. Fallback is the breadboard. Pending `hardware/pcb/fab/` and `drc.json`. |
| Integration risk | 0.25 | 6 | 7 sensors, 17 of 20 GPIOs used, Glyph pad numbering taken from a library and an image, not a continuity check. Pending `hardware/scripts/check_netlist.py` and S7 compile. |
| Tooling on this machine | 0.05 | 7 | KiCad CLI present; OpenSCAD, ngspice, Freerouting not installed (fallbacks exist, installs need approval). |
| Safety | 0.10 | 6 | A mains CT needs a pigtail made by a qualified person; if mains is disallowed the DC fan plus INA219 drops current sensing to three modalities. |

Weighted sum: 1.60 + 1.20 + 1.25 + 1.50 + 0.35 + 0.60 = 6.50.

What would raise it: Gerbers uploaded with a confirmed arrival date (schedule to 7-8); a pin-by-pin continuity check of the Glyph and a clean `check_netlist.py` (integration to 8); a confirmed yes on outside parts (safety to 8).

## 2. WORKING: 5.2

| Sub-criterion | Weight | Score | Evidence / note |
|---|---|---|---|
| Algorithm soundness | 0.20 | 7 | Median/MAD baseline, robust z, 3-of-4 persistence, EWMA, slope, time-to-limit: standard and explainable (plan 2.8). Design review only. |
| Detection on simulated faults, false alarms | 0.20 | 5 | **Pending evidence** `sim/out/results.json`. Neutral 5 until then. Plan acceptance: 0 ALERT in 48 h healthy holdout, F1 step and F4 within 60 s, positive lead time on F1 ramp and F5. |
| Sensing physics | 0.20 | 5 | See the analysis below. Pending the day-1/2 fan measurements. |
| Circuit design | 0.15 | 7 | CT burden: 0.25 A gives 0.275 V rms and full scale about 0.93 A rms (plan section 10). Open-burden clamp and 10 k series limit GPIO current below 0.5 mA. Pending `sim/spice/` results and ERC/DRC JSON. |
| Measured on real hardware | 0.15 | 2 | Nothing is built. The plan's own section 8 says ERC/DRC prove connectivity not function, and the sim proves logic not field accuracy. |
| Firmware timing | 0.10 | 4 | I2C FIFO + OLED + SD + I2S + ADC on one MCU, untested. OLED full frame is about 25 ms (arithmetic). Pending S7. |

Weighted sum: 1.40 + 1.00 + 1.00 + 1.05 + 0.30 + 0.40 = 5.15.

Sensing physics, with the plan's numbers:
- Good: the 1x line. MPU-6050 noise is 400 ug/rtHz. In the +-1.5 Hz band (3 Hz wide) over three axes that is about 1.2 mg, against an assumed 1x of 20 mg: SNR about 24 dB. The imbalance story is credible if the 20 mg is real.
- Weak: bearing wear. The 120-450 Hz band `vib_hf_g` sits over the 260 Hz DLPF corner and the 500 Hz Nyquist at 1 kHz ODR. Content above about 260 Hz is attenuated and some is folded. In the 120-260 Hz part the noise is about 400 ug x sqrt(140) = 4.7 mg per axis, while the simulated bearing fault reaches 10 mg. That is marginal and only visible after weeks of drift, not on a fresh fault.
- Unproven: every amplitude (1x 0.020 g, blade tone 55 dB, +15 C motor rise, current response to blocked airflow) is an assumption. The plan labels plots "synthetic".
- Puck mounting stiffness above 200 Hz is unknown (plan section 8).

What would raise it: `results.json` meeting the plan's acceptance on a seed different from the tuning seed (to 7); 24 h of real healthy fan logging showing stable features and a measured tape-on-blade 1x step (to 7-8); a golden-vector host test passing within 1 % (firmware to 6).

## 3. HOW WELL IT SOLVES THE PROBLEM STATEMENT: 7.0

Problem statement: low-cost retrofit predictive maintenance for PCB/CNC machines, monitoring vibration, temperature, current and acoustics; baseline, progressive degradation, early alerts.

| Sub-criterion | Weight | Score | Evidence / note |
|---|---|---|---|
| Four modalities | 0.20 | 8 | 19 features across vib, sound, current, temperature (plan 2.8). Vibration only under 260 Hz. |
| Baseline | 0.15 | 9 | 72 h healthy learning, histogram median/MAD, explicit relearn on the button. |
| Progressive degradation | 0.15 | 8 | EWMA z, slope t-stat, time-to-limit (assumes a linear trend). Pending sim F1 ramp and F5. |
| Early alerts | 0.15 | 7 | OLED, RGB LED, buzzer, Wi-Fi AP dashboard (`docs/SCREEN_DECISION.md`). No push message or cloud. Lead time is unproven. |
| Low cost | 0.10 | 6 | About Rs 4.6k shop parts + Rs 1.2k PCB + Rs 1k print + about Rs 0.6k CT parts for one unit. Cheap for a prototype; no comparison with commercial monitors was measured. Pending `docs/budget.csv`. |
| Retrofit, no machine modification | 0.10 | 7 | Clamp-on CT, glued or magnet plate, taped probe. Install time not measured. |
| Applicability to PCB/CNC machines | 0.15 | 3 | See below. |

Weighted sum: 1.60 + 1.35 + 1.20 + 1.05 + 0.60 + 0.70 + 0.45 = 6.95.

The honest gap: the demo machine is a 20 Hz mains fan. A PCB-drill or CNC spindle turns at 10,000-60,000 rpm, so its 1x is 170-1000 Hz, which is above what an MPU-6050 at 1 kHz ODR can see (its own catalog note says OK for 1x/imbalance, weak for bearing bands). A VFD-fed spindle also has non-50 Hz, PWM-chopped current, which an SCT-013 is not made for. The baseline also assumes one operating mode; CNC machines change speed and load all the time, and the plan's "SPEED CHANGED" banner is only a stopgap (per-mode baselines are future work). The concept transfers; this hardware does not, without a faster accelerometer and a VFD-capable current probe.

What would raise it: a second sensor option noted for spindles (a 3-axis accelerometer with several kHz bandwidth) and per-mode baselines keyed by speed and current (CNC to 5-6); a measured end-to-end alert lead time on the real fan (alerts to 8); a documented unit cost at 100 pieces (low cost to 7).

## 4. Plan rubric (weighted, out of 100)

Required by BUILD_PLAN section 5 (S5). Scores are 1-5, points = weight x score / 5.

| Criterion | Weight | Score (1-5) | Points | Justification |
|---|---|---|---|---|
| Problem fit | 25 | 4 | 20.0 | Everything asked for is there; CNC spindle speeds are out of reach for the sensors. |
| Technical soundness and evidence | 20 | 3 | 12.0 | Reasoned design, no results yet (pending `sim/out/results.json`, ERC/DRC). |
| Feasibility in the remaining 3.5 days | 20 | 3 | 12.0 | Doable, but with the PCB timing and pinout unverified. |
| Cost vs budgets | 10 | 4 | 8.0 | Rs 4,579 of 5,000, but outside parts are on top. |
| Non-invasive retrofit / install time | 10 | 4 | 8.0 | Clamp, glue/magnet, taped probe; pigtail needs an electrician. |
| Demo-ability and explainability | 10 | 4.5 | 9.0 | Live tape-on-blade step, OLED with plain-language hint, replay of recorded drift. |
| Scalability to CNC/PCB machines | 5 | 2 | 2.0 | Sensor bandwidth and VFD current. |
| **Total** | 100 | | **71.0** | |

The 10-point axis scores above are from different sub-criteria and are not a direct conversion of this total.

## 5. Weaknesses and unproven items (consolidated)

1. Nothing is verified on hardware. All signal amplitudes are assumed.
2. MPU-6050 cannot see bearing-fault bands on a fast spindle; `vib_hf_g` is partly beyond the DLPF.
3. Single-mode baseline; speed or load changes look like faults or need manual relearn.
4. A 72 h learn needs a known-good machine; a worn machine would be learned as normal.
5. Current sensing needs mains-safe handling (outside part, qualified person) and is a 50/60 Hz sensor.
6. PCB turnaround and the upload portal are unconfirmed; the Glyph pad numbering has not been continuity-checked.
7. The ICS-43434 microphone is end-of-life (a pin-compatible alternative exists in the PCBCupid range, per the plan).
8. Firmware timing on one core is untested.
9. No remote or cloud alerting; the local AP dashboard only.

## 6. Re-scoring checklist (when other streams finish)

| Cell | Replace with | File |
|---|---|---|
| Detection on simulated faults | measured pass/fail against the plan acceptance list | `sim/out/results.json` |
| Circuit design | spice checks: ADC 0.15-3.10 V to 0.9 A, open burden under 1 mA, VMID settle under 0.3 s, MOSFET Vds under 0.1 V | `sim/spice/`, `images/spice_*.png` |
| Integration risk | ERC and DRC counts, netlist check | `hardware/schematic/erc.json`, `hardware/pcb/drc.json` |
| Budget | recomputed totals | `docs/budget.csv`, `cad/out/print_estimate.json` |
| Firmware timing | compile and golden test results | `firmware/` |
