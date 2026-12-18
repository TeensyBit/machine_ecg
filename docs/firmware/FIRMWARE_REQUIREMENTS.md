# Machine-ECG puck: firmware requirements (BLE data streaming)

Version 0.1, 18 Dec 2026. Branch `Thuml`. Audience: the firmware developer.
Purpose: the puck must stream raw sensor data over BLE to a PC so the gearbox ML models (wear ID, thupid score,
chip detection, max-load, anomalies) can be trained and demonstrated. Raw data first; on-device features second.

How to read the numbers: values marked **[derived]** come from the datasheets and the hardware notes in `CONTEXT.md`.
Values marked **[verify]** are my proposals that must be checked on the bench. Nothing here has been measured on the
real gearbox, which is still being 3D printed. The firmware has not been started (only `firmware/mic_test` exists).

## 1. Hardware the firmware talks to (rev 9)

- MCU: ESP32-S3 Glyph. Dual core. Powered by LiPo or USB-C.
- IMU: GY-521 MPU-6050, I2C address 0x68 (AD0 to GND). SDA = IO14, SCL = IO13, INT = IO15 (rev 11 pin map; INT is wired but unused by the firmware).
- Mic: ICS-43434, I2S, LR pin to GND so data is on the LEFT slot. SCK = IO16, WS = IO18, SD = IO17.
- Temperature: DS18B20 probe on 1-Wire, IO9, 4.7 k pull-up (R1).
- Current: ACS712 module on IO10 (ISENSE). Output = VCC/2 minus sensitivity x current, so the reading FALLS as
  current rises. Sensitivity depends on the module: 185 mV/A (05B), 100 mV/A (20A), 66 mV/A (30A). Use 12 dB attenuation.
- No buttons or LEDs are routed on the puck. Anything the user must press has to come from the PC over BLE.

## 2. What must stream (summary)

| Stream | Sensor | Sample rate | Resolution on the wire | Raw data rate |
|---|---|---|---|---|
| IMU | MPU-6050 accel x,y,z + gyro x,y,z | 1000 Hz | 6 x int16 | 12.0 kB/s |
| MIC | ICS-43434 | 16 000 Hz | 1 x int16 | 32.0 kB/s |
| CUR | ACS712 on IO10 | 4000 Hz | 1 x uint16 (raw ADC counts) | 8.0 kB/s |
| TEMP | DS18B20 | 1 Hz | int16, 0.0625 C per count | 2 B/s |
| TEMP2 | MPU-6050 die temperature | 1 Hz | int16 raw | 2 B/s |
| STATUS | battery, drops, rates, flags | 1 Hz | see section 7 | about 40 B/s |

Total payload about 52 kB/s. With a 10-byte header per packet the on-air payload is about 54.4 kB/s (435 kbit/s).

## 3. Per-sensor requirements

### 3.1 IMU (MPU-6050): 1000 samples per second [derived]
- The MPU-6050 accelerometer outputs at most 1 kHz, so 1 kHz is the highest useful accel rate. Do not ask for 8 kHz:
  that only applies to the gyro with the filter off, and mixing rates breaks the FIFO.
- Register setup: DLPF_CFG = 0 (accel bandwidth 260 Hz, the widest) with SMPLRT_DIV = 7. This gives 8 kHz / 8 = 1 kHz.
  The alternative DLPF_CFG = 1 with DIV = 0 also gives 1 kHz but narrows the band to about 184 Hz. Use the first.
- Why 1 kHz: the output shaft turns at only a few Hz, so for the 18T input gear the mesh frequency is expected
  around 18 x f_in, tens of Hz up to about 100 Hz, with harmonics and sidebands spaced at f_in. 1 kHz covers the
  fundamental plus several harmonics. Higher content is picked up by the mic and the current stream. **[verify]** the real
  shaft speed once the rig runs.
- Aliasing note: the accel filter is 260 Hz wide but the sample rate is 1 kHz, so energy between 260 and 500 Hz is only
  partly attenuated. That is acceptable. Record the setting in the status packet so the PC knows.
- Accel range: +-4 g (8192 LSB/g) by default, so a SHOCK event does not clip. Make it settable to +-2 / 8 / 16 g.
- Gyro: enabled by default for data collection, +-500 dps. It costs 6 B per sample and lets us test in the sensor
  ablation whether the gyro adds anything. It must be switchable off from the PC (IMU then 6 B per sample, 6 kB/s).
- Read path: FIFO with accel and gyro enabled (12 B per sample, FIFO holds 1024 B = 85 samples = 85 ms).
  The MPU-6050 has no FIFO watermark interrupt, only DATA_READY and FIFO overflow. So:
  The interrupt is NOT used. Timestamps are calculated forward: sample k is stamped start + k x 1 ms, where start is
  read from esp_timer right after the FIFO is enabled (decision 18 Dec 2026).
  1. A task polls the FIFO count (0x72/0x73) and burst-reads 216 B (18 samples) whenever at least that much is available.
  2. The FIFO fill is only a sanity check (re-anchor if it disagrees by more than 50 samples) and overflow detector.
  3. On overflow: reset the FIFO, set the `overflow` flag on the next packet, and count it. Never hide it.
- I2C at 400 kHz (the MPU-6050 maximum). Bus load is about 25-30%.
- Measured rate is computed from the sample count per second and reported in STATUS (1000.0 Hz on the bench).
- Mounting: the puck is fixed to the printed frame. The firmware does not rotate axes. The PC handles orientation.
- Discard the first 100 ms after power-up or reconfiguration (filter settling). **[verify]**

### 3.2 Microphone (ICS-43434): 16 000 samples per second [derived]
- I2S standard mode, receive only, 16 kHz sample rate, 32-bit slot, BCLK = 64 x 16 kHz = 1.024 MHz, left slot.
- 16 kHz is valid for this part (low-power mode). The range 18.75 to 23 kHz is NOT allowed. Do not use 22.05 kHz.
- Wire format: take the top 16 bits of the 24-bit sample (shift right by 8) and send int16. 24-bit raw would cost
  48 kB/s and the extra bits are mostly noise at this level.
- Bandwidth to 8 kHz covers gear whine, bearing noise and the chipped-tooth knock.
- Discard the first 250 ms after the I2S clock starts (microphone start-up). **[verify]**
- DMA: at least 4 buffers of 256 frames. Never call BLE functions from the I2S task.
- Optional mode `MIC_8K`: decimate 16 kHz to 8 kHz in firmware with a proper low-pass filter (not by dropping samples).
  This is a fallback if the BLE link cannot carry the full stream.
- The I2S clock comes from the ESP32 itself, so mic timing is exact relative to `esp_timer`.

### 3.3 Motor current (ACS712 on IO10): 4000 samples per second [verify]
- Why this rate: the brushed motor current has a ripple at the commutation frequency and at the gear-mesh rate. These are
  the "current ripple" features in the plan. 4 kSPS captures up to 2 kHz. The ACS712 itself is good to tens of kHz.
- Acquire with the ESP32-S3 ADC1 in continuous (DMA) mode at 20 kSPS, then average 5 samples to give 4 kSPS. Averaging
  cuts the ADC noise and acts as the anti-alias filter. Continuous-mode limits on the S3 are about 0.6 to 83 kSPS (verify
  against the installed ESP-IDF headers).
- Attenuation 12 dB (`ADC_ATTEN_DB_12`), 12-bit. The ADC is nonlinear near the top of its range, so keep the zero point
  (VCC/2, about 2.5 V) inside the calibrated region. If the zero point reads above about 2.6 V, report a flag.
- Send RAW ADC counts (uint16). The PC converts to amps. Also provide a calibration command `CAL_ZERO`: with the motor
  OFF, average 1 s and store the zero count in NVS. Report the stored value in STATUS.
- Also report in STATUS the ADC calibration scheme in use (curve fitting or line fitting) and the module range
  (05B/20A/30A), which the PC sets with `SET_CUR_RANGE`.
- Do not use `analogRead()` in a loop for this stream. It is too slow and jittery.

### 3.4 Temperature (DS18B20): 1 sample per second [derived]
- Temperature changes over minutes. 1 Hz is more than enough. Do not go faster.
- 12-bit resolution (0.0625 C). Conversion takes up to 750 ms, so it must be NON-BLOCKING: start a conversion, do other
  work, read 800 ms later. Skip-ROM, single probe.
- If the probe is missing or the CRC fails, send the value 0x8000 (invalid) and set a flag. Never block streaming.
- Also report the MPU-6050 die temperature once per second (separate field).
- The 1-Wire timing is sensitive. Keep it on one core with the BLE host on the other core, or use the RMT peripheral.

## 4. Timing and synchronisation
- Single time base: `esp_timer_get_time()` in microseconds.
- Every packet carries `t0_us`, the device time of its FIRST sample (low 32 bits, the PC unwraps it, it wraps every 71 min).
- For the IMU, `t0_us` comes from the DATA_READY timestamps. For the mic, count frames from the first valid frame.
  For the current, count ADC frames the same way.
- Required alignment between streams after the PC applies the timestamps: within 2 ms.
- Command `PING` returns the device time in microseconds, so the PC can estimate the clock offset and drift.
- Command `MARK n` inserts a MARK packet (16-bit id plus `t0_us`) into the stream. The PC uses it to label run boundaries
  such as "G2, load L2, start". Markers are the only labelling the firmware does.

## 5. Firmware architecture
- Framework: PlatformIO with arduino-esp32 3.x on top of ESP-IDF, BLE with NimBLE (NimBLE-Arduino). **[verify]** the
  installed core before locking this. `firmware/mic_test` already shows the board config and USB CDC flags.
- Core 0: BLE host and the transmit task. Core 1: sensor tasks (IMU read, I2S read, ADC read, 1-Wire).
- One lock-free single-producer, single-consumer ring buffer per stream, packetised at the final size (section 6).
  Sizes: IMU 1 s (12 kB), MIC 1 s (32 kB), CUR 1 s (8 kB). Use PSRAM for larger buffers only if the Glyph has it **[verify]**.
- Transmit priority when the link is congested: STATUS and MARK first, then IMU and CUR, then MIC. If buffers fill,
  drop whole MIC packets first, increment the stream's drop counter and set the `gap` flag on the next packet.
  Never drop silently and never block a sensor task on BLE.
- USB serial logging is allowed only when not streaming. Keep logging off the hot path.
- Settings (rates on/off, ranges, current zero, current range) are stored in NVS and restored on boot.

## 6. BLE design

### 6.1 Link
- BLE 5, LE 2M PHY requested by the puck after connection, Data Length Extension 251 B, ATT MTU 247 (244 B payload).
- Connection interval 15 ms (request 7.5 to 15 ms), slave latency 0, supervision timeout 4 s. Several notifications must
  be sent per connection event (at least 4).
- Device name `MECG-xxxx` where xxxx = last 4 hex digits of the MAC. Advertise when not connected. One central at a time.
- The PC will likely be Windows with Python and `bleak`. Windows does not let the PC choose the PHY, so the link may fall
  back to 1M PHY. This is the main risk. See section 10, milestone M0.

### 6.2 GATT (128-bit UUIDs to be generated once and fixed in a shared header)
- Service `MECG` containing:
  - `CTRL` (write, write without response): commands from the PC.
  - `DATA` (notify): all sensor packets, multiplexed by the `type` byte.
  - `STATUS` (read, notify at 1 Hz): device state and counters.
- Standard Device Information service (firmware version, hardware rev 9) and Battery service if the Glyph can read its
  battery voltage **[verify]**.

### 6.3 Packet format (little-endian, 10-byte header)
| Offset | Size | Field |
|---|---|---|
| 0 | u8 | type: 1 IMU, 2 MIC, 3 CUR, 4 TEMP, 5 MARK |
| 1 | u8 | flags: bit0 gap before this packet, bit1 first packet after start, bit2 sensor fault |
| 2 | u16 | seq: per stream, increments by 1 per packet |
| 4 | u32 | t0_us: device time of the first sample |
| 8 | u16 | n: number of samples (or values) in the payload |
| 10 | ... | payload, sample-interleaved |

Fixed packet sizes, so everything fits one 244-byte notification:
- IMU: 18 samples x 12 B (ax, ay, az, gx, gy, gz as int16) = 216 B, 226 B total, about 55.6 packets/s.
- MIC: 112 samples x int16 = 224 B, 234 B total, about 142.9 packets/s.
- CUR: 112 samples x uint16 = 224 B, 234 B total, about 35.7 packets/s.
- TEMP: n = 2: DS18B20 (int16, 1/16 C) and MPU die temp (int16 raw), plus flags for validity.
- MARK: payload u16 marker id.
Total about 234 notifications per second, about 54.4 kB/s. If the gyro is off, IMU packets hold 36 samples of 6 B.

### 6.4 Control commands (CTRL characteristic, first byte = opcode)
START, STOP, SET_STREAMS (bit mask IMU/MIC/CUR/TEMP), SET_IMU (accel range, gyro on/off, gyro range),
SET_MIC_MODE (16K or 8K), SET_CUR_RANGE (05B/20A/30A), CAL_ZERO, PING, MARK n, GET_STATUS, RESET_COUNTERS, REBOOT.
Every command is answered with an ack in STATUS (opcode plus result code). Unknown opcodes must be rejected, never ignored.
STOP must stop all sensor tasks within 100 ms. START must begin all streams with the first-packet flag.

### 6.5 STATUS contents (1 Hz and on request)
Firmware version, state (IDLE, STREAMING, ERROR), uptime, battery voltage, BLE MTU and PHY in use, connection interval,
per-stream packets sent and packets dropped, IMU overflow count, measured IMU rate in Hz (from the forward timeline), accel and gyro ranges,
ADC zero count, ADC calibration scheme, current range, error flags (IMU not found, mic no data, probe missing, ADC zero
out of range), free heap.

## 7. Streaming profiles
- P1 FULL RAW (default for data collection): everything in section 2, about 52 kB/s payload.
- P2 LITE (fallback if P1 drops packets): IMU accel only at 1 kHz (6 kB/s), CUR at 2 kSPS (4 kB/s), MIC decimated to 8 kHz
  (16 kB/s). About 26 kB/s.
- P3 FEATURES (the demo and the real product): the puck sends one FEATURES packet every 0.5 s, about 100 B each, about
  0.2 kB/s. Contents mirror `sim/features.py`: per-axis RMS, peak, crest factor and kurtosis of the vibration, spectral band
  energies, mic band powers, current mean, RMS and ripple, temperature. The exact list is agreed with the ML side after the
  first real recordings, because `sim/features.py` is still written for the old fan. P3 is not needed for the first
  data collection.

## 8. Non-functional requirements
- Sustained P1 streaming for at least 30 minutes with zero silent loss. Counted drops are allowed, but should be below
  0.1% of packets.
- A 60 s recording must have continuous time stamps. This matches the data-collection protocol of 60 s per cell.
- START to first data in under 1 s.
- Reconnect: on disconnect stop streaming and re-advertise within 2 s. After reconnect the PC must send START again.
- Stability under motor noise: the motor and its 5 V supply are noisy. The IMU, the ADC zero and the mic must not reset or
  hang while the motor runs. Log any I2C error and recover the bus.
- Power: the puck runs from the LiPo plus the Glyph. Target at least 2 hours of P1 streaming **[verify]**.
- No WiFi running at the same time (it disturbs BLE and the ADC).

## 9. Acceptance tests (all run with the real puck on the printed gearbox frame when available)
1. Throughput test: a dummy-data mode (`SELFTEST`) streams counter packets at the full P1 rate for 10 minutes. PC checks
   the sequence numbers. Pass: no gaps, at least 60 kB/s sustained.
2. IMU: with the motor off the puck on a table, 1 g on the vertical axis within 5%. Tap test shows the same pulse on
   accel and, within 2 ms, on the mic.
3. IMU rate: the measured rate is within 2% of 1000 Hz and is reported in STATUS.
4. Mic: a 1 kHz tone from a phone shows a clean peak at 1 kHz in the PC FFT, no steps or clicks at packet borders.
5. Current: `CAL_ZERO` with the motor off gives a stable zero. Running the motor drops the count by roughly
   sensitivity x current. Turning the motor on and off is visible within one packet.
6. Temperature: the reading follows a warm finger on the probe within 1 C of a reference.
7. Packet loss under a forced disconnect and reconnect: the PC sees the gap flag and the stream restarts cleanly.
8. 30-minute P1 run with the motor on: zero resets, drop rate below 0.1%.

## 10. Milestones for the firmware developer
- M0: BLE throughput test only (the `SELFTEST` mode). Decide P1 versus P2 from the result on the real PC. Do this first.
- M1: IMU stream with correct timestamps and rate measurement.
- M2: current stream (continuous ADC) plus `CAL_ZERO`, then temperature.
- M3: mic stream. Check alignment with the IMU using the tap test.
- M4: all streams together, STATUS, MARK, reconnect, NVS settings. 30-minute run.
- M5 (after first real recordings): FEATURES mode (P3).

## 11. PC side (not firmware, but the tests need it)
A Python receiver (`logger.py`, using `bleak`) that connects, sends START, writes each stream to its own file with the
unwrapped timestamps, shows packet-loss counters live, and sends MARK on keypress. Output goes to
`data/<session>/imu.csv`, `mic.wav` (16 kHz), `cur.csv`, `temp.csv`, `marks.csv`. This is part of the ML plan.

## 12. Open questions (need an answer from the team before M4)
1. Does the Glyph have PSRAM, and can it read the LiPo voltage?
2. Which ACS712 range was bought (05B, 20A or 30A)? This sets the current resolution.
3. The real output-shaft speed of the printed gearbox at the chosen supply voltage. This confirms or changes the 1 kHz IMU rate.
4. Which PC and Bluetooth adapter will be used on stage? A Bluetooth 5 adapter on Windows 11 is strongly preferred.
5. Is one central (one PC) enough, or must a phone also connect?
