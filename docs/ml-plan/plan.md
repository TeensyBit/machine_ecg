# Thupid model plan: gearbox only (18-19 Dec 2026)

The machine is the geared BO motor with swappable gear pairs. Nothing about the fan is used. The full illustrated report is `report.html` in this folder.

## Goal
- The puck learns the motor's own baseline, then tells which gear is running, how worn it is (thupid score), whether a tooth is chipped, how close the load is to the gearbox limit, and when something violent happens.

## Right now (prints and firmware pending)
- Grow `firmware/mic_test` into a raw logger: MPU-6050 1 kHz, mic 16 kHz, ACS712 4 kHz, DS18B20 1 Hz, one shared timestamp, USB serial.
- Write `logger.py` on the laptop: one file per run plus a `runs.csv` row for every run.
- Rewrite `sim/features.py` for a gearbox: gear-mesh harmonics, sidebands, envelope, current ripple. Drop every fan feature.
- Make a synthetic gearbox signal generator so the whole pipeline runs before the prints arrive.
- Try the logger on the bare motor with hand-made faults (nicked wheel, tape mass, finger brake).

## Data collection
- Same frame, motor, supply and puck position every run. Mark the clip position.
- Stage 1: G0 to G4, no load. Stage 2: G0, G1, G2, G3, GX each with L1, L2, L3.
- Per cell: 3 full remounts, 60 s each, drop the first 10 s, at least 2 sessions, shuffled order.
- Labels come from `runs.csv`, never typed per window.

## Models
- Baseline: per-machine z-score against G0 ("learns your machine").
- Stage 1 gear ID: LDA, then k-NN or a small random forest.
- Thupid score: 1-D wear axis from LDA/PLS, G0 = 100, G4 = 0, isotonic map, so in-between wear interpolates.
- Chip: envelope kurtosis plus once-per-revolution impulse energy, raises a CHIPPED flag.
- Max load and meter: current and vibration growth per gear, extrapolate to a limit, meter = load / max.
- Stage 4: jam rule on current and speed, shock rule on vibration peak, distance from all recorded signatures for unknown anomalies.

## Which sensor matters
- Retrain with each sensor group removed and alone, rank by leave-one-session-out score drop, confirm with permutation importance.

## Validation, demo, risks
- Leave-one-session-out and leave-one-remount-out. If accuracy drops across remounts, the model learned the mounting.
- Demo: baseline G0, swap gears live, add loads and watch the meter, swap in GX, pinch the shaft for JAM, show the sensor ranking.
- Prints late: use BO-wheel faults as wear steps. Steps not separable: merge to healthy, mid, worn, chipped. Firmware late: run models on the laptop.
