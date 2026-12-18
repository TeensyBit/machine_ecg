# Thuml branch - context snapshot (18 Dec 2026)

Project: machine_ecg, PCB Cupid Hackathon 4.0, Team 53. ESP32-S3 puck (MPU-6050 vib, ICS-43434 mic, DS18B20, ACS712 current, BLE).
Goal on this branch: ML models for the BO-motor GEARBOX rig (fan is dropped).

Rig (v5): module 1.5 spur gears, 18T in / 25T out. States G0 healthy, G1-G4 progressive wear, GX chipped tooth. Loads L1-L3 (~25/50/75 N.mm, unverified) via friction caps.
Status: gearbox sent to 3D printing; firmware not done; no real data yet. All figures in report.html are schematic, not measured.

Stages: 1 gear-wear ID; 2 thupid score + chip detection under load; 3 max-load prediction + meter; 4 extreme-anomaly (JAM/SHOCK/UNKNOWN). Sensor ablation (LOSO) ranks which sensors carry the signature.

Files here: plan.md (short plan), report.html (illustrated report), make_report.py (generates it).
Known v5 caveats: ~19 deg lost motion, cap 0.8 mm above gears, frame resonance (use same frame), PLA creep.
Next steps when started: logger firmware from firmware/mic_test, logger.py, rework sim/features.py for gearbox, collect data per run matrix.
Repo notes: commit 0276e30 holds large STEP files (~200 MB); push of it previously failed with HTTP 408.
