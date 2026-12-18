// machine_ecg firmware, block 1: MPU-6050 at 1 kHz streamed over the USB serial port.
// Spec: docs/firmware/FIRMWARE_REQUIREMENTS.md. Later blocks (current, temperature, mic, BLE) plug in beside this one.
//
// Serial commands (send one character):
//   S start   X stop   T text (CSV) mode   B binary mode   P print status   ? help
// Binary mode frame: A5 5A | type u8 | flags u8 | seq u16 | t0_us u32 | n u16 | payload  (little-endian).
// The A5 5A sync word exists only for UART; the BLE packet will be the same without it.
#include <Arduino.h>
#include "config.h"
#include "imu.h"
#include "ble.h"
#include "mic.h"
#include "temp.h"
#include "cur.h"

static bool binaryMode = false;
static bool streaming = false;
static uint16_t seqImu = 0, seqStat = 0;
static uint32_t uartDrops = 0;
static bool uartGap = false;
static uint32_t lastStat = 0;
static uint16_t seqMic = 0, seqTemp = 0, seqCur = 0;
static double curSum = 0; static uint32_t curN = 0; static int curMin = 4095, curMax = 0;
static double micSumSq = 0; static uint32_t micN = 0; static int micPeak = 0;

static void put16(uint8_t *p, uint16_t v) { p[0] = v; p[1] = v >> 8; }
static void put32(uint8_t *p, uint32_t v) { p[0] = v; p[1] = v >> 8; p[2] = v >> 16; p[3] = v >> 24; }

// Returns false (and counts a drop) if the host is not reading fast enough. Never blocks the sensor path.
static bool uartWrite(const uint8_t *buf, size_t n) {
  if ((size_t)Serial.availableForWrite() < n) { uartDrops++; uartGap = true; return false; }
  Serial.write(buf, n);
  return true;
}

static void sendImuBinary(const ImuBlock &b, uint16_t seq) {
  uint8_t pkt[2 + 10 + IMU_PKT_SAMPLES * IMU_SAMPLE_BYTES];
  pkt[0] = 0xA5; pkt[1] = 0x5A;
  pkt[2] = PKT_IMU;
  pkt[3] = b.flags | (uartGap ? FLAG_GAP : 0);
  put16(&pkt[4], seq);
  put32(&pkt[6], b.t0_us);
  put16(&pkt[10], IMU_PKT_SAMPLES);
  uint8_t *p = &pkt[12];
  for (int i = 0; i < IMU_PKT_SAMPLES; i++)
    for (int k = 0; k < 6; k++) { put16(p, (uint16_t)b.s[i][k]); p += 2; }
  if (uartWrite(pkt, sizeof(pkt))) uartGap = false;
}

static void sendMicBinary(const MicPkt &m, uint16_t seq) {
  uint8_t pkt[2 + 10 + MIC_PKT_SAMPLES * 2];
  pkt[0] = 0xA5; pkt[1] = 0x5A;
  pkt[2] = PKT_MIC; pkt[3] = m.flags | (uartGap ? FLAG_GAP : 0);
  put16(&pkt[4], seq);
  put32(&pkt[6], m.t0_us);
  put16(&pkt[10], MIC_PKT_SAMPLES);
  uint8_t *p = &pkt[12];
  for (int i = 0; i < MIC_PKT_SAMPLES; i++) { put16(p, (uint16_t)m.s[i]); p += 2; }
  if (uartWrite(pkt, sizeof(pkt))) uartGap = false;
}

// Drains the mic queue: BLE always, UART only in binary mode (text mode prints a level in the STAT line instead).
static void pumpMic(bool stream) {
  MicPkt m;
  while (micGet(m)) {
    if (!stream) continue;
    for (int i = 0; i < MIC_PKT_SAMPLES; i++) { micSumSq += (double)m.s[i] * m.s[i]; if (abs(m.s[i]) > micPeak) micPeak = abs(m.s[i]); }
    micN += MIC_PKT_SAMPLES;
    bleSendMic(m, seqMic);
    if (binaryMode) sendMicBinary(m, seqMic);
    seqMic++;
  }
}

static void sendCurBinary(const CurPkt &c, uint16_t seq) {
  uint8_t pkt[2 + 10 + CUR_PKT_SAMPLES * 2];
  pkt[0] = 0xA5; pkt[1] = 0x5A;
  pkt[2] = PKT_CUR; pkt[3] = c.flags | (uartGap ? FLAG_GAP : 0);
  put16(&pkt[4], seq);
  put32(&pkt[6], c.t0_us);
  put16(&pkt[10], CUR_PKT_SAMPLES);
  uint8_t *p = &pkt[12];
  for (int i = 0; i < CUR_PKT_SAMPLES; i++) { put16(p, c.s[i]); p += 2; }
  if (uartWrite(pkt, sizeof(pkt))) uartGap = false;
}

// Drains the current queue: BLE always, UART only in binary mode (text mode reports mean/min/max in the STAT line).
static void pumpCur(bool stream) {
  CurPkt c;
  while (curGet(c)) {
    if (!stream) continue;
    for (int i = 0; i < CUR_PKT_SAMPLES; i++) { curSum += c.s[i]; if (c.s[i] < curMin) curMin = c.s[i]; if (c.s[i] > curMax) curMax = c.s[i]; }
    curN += CUR_PKT_SAMPLES;
    bleSendCur(c, seqCur);
    if (binaryMode) sendCurBinary(c, seqCur);
    seqCur++;
  }
}

// Once per second: DS18B20 (1/16 C) plus MPU-6050 die temperature. UART text mode prints "# TEMP ..." lines.
static void pumpTemp() {
  TempReading r;
  if (!tempGet(r)) return;
  int16_t die = TEMP_INVALID;
  if (!imuDieTemp(die)) die = TEMP_INVALID;
  bleSendTemp(r.t_us, r.flags, r.raw, die, seqTemp);
  if (binaryMode) {
    uint8_t pkt[2 + 10 + 4];
    pkt[0] = 0xA5; pkt[1] = 0x5A; pkt[2] = PKT_TEMP; pkt[3] = r.flags | (uartGap ? FLAG_GAP : 0);
    put16(&pkt[4], seqTemp); put32(&pkt[6], r.t_us); put16(&pkt[10], 2);
    put16(&pkt[12], (uint16_t)r.raw); put16(&pkt[14], (uint16_t)die);
    uartWrite(pkt, sizeof(pkt));
  } else {
    char l[96];
    int n;
    if (r.raw == TEMP_INVALID) n = snprintf(l, sizeof(l), "# TEMP probe=INVALID (no probe or CRC error, errors=%lu) mpu_die=%.1fC\n", (unsigned long)tempErrors(), die == TEMP_INVALID ? 0.0f : die / 340.0f + 36.53f);
    else n = snprintf(l, sizeof(l), "# TEMP probe=%.2fC mpu_die=%.1fC\n", r.raw / 16.0f, die == TEMP_INVALID ? 0.0f : die / 340.0f + 36.53f);
    uartWrite((const uint8_t *)l, n);
  }
  seqTemp++;
}

static void sendImuText(const ImuBlock &b) {
  // t_us is the block start; per-sample time = t_us + i * 1000000 / IMU_RATE_HZ
  static char line[IMU_PKT_SAMPLES * 56 + 8];
  size_t len = 0;
  for (int i = 0; i < IMU_PKT_SAMPLES; i++) {
    len += snprintf(line + len, sizeof(line) - len, "%lu,%d,%d,%d,%d,%d,%d\n",
                    (unsigned long)(b.t0_us + (uint32_t)i * (1000000UL / IMU_RATE_HZ)),
                    b.s[i][0], b.s[i][1], b.s[i][2], b.s[i][3], b.s[i][4], b.s[i][5]);
  }
  if (uartWrite((const uint8_t *)line, len)) uartGap = false;
}

static void sendStatus() {
  ImuStats s = imuStats();
  if (binaryMode) {
    // STATUS payload: samples u32 | overflows u32 | uart_drops u32 | sync_errors u32 | rate_x10 u16 | who_am_i u8 | pad u8
    uint8_t pkt[2 + 10 + 20];
    pkt[0] = 0xA5; pkt[1] = 0x5A;
    pkt[2] = PKT_STATUS; pkt[3] = 0;
    put16(&pkt[4], seqStat++);
    put32(&pkt[6], (uint32_t)esp_timer_get_time());
    put16(&pkt[10], 1);
    put32(&pkt[12], s.samples);
    put32(&pkt[16], s.overflows);
    put32(&pkt[20], uartDrops);
    put32(&pkt[24], s.sync_errors);
    put16(&pkt[28], (uint16_t)(s.rate_hz * 10.0f));
    pkt[30] = s.who_am_i; pkt[31] = 0;
    uartWrite(pkt, sizeof(pkt));
  } else {
    char l[240];
    int n = snprintf(l, sizeof(l), "# STAT samples=%lu rate=%.1fHz overflow=%lu uart_drop=%lu sync_err=%lu who=0x%02X mic_pkts=%lu mic_drop=%lu mic_rms=%.0f mic_peak=%d cur_pkts=%lu cur_drop=%lu cur_mean=%.0f cur_min=%d cur_max=%d\n",
                     (unsigned long)s.samples, s.rate_hz, (unsigned long)s.overflows,
                     (unsigned long)uartDrops, (unsigned long)s.sync_errors, s.who_am_i,
                     (unsigned long)micPackets(), (unsigned long)micDrops(), micN ? sqrt(micSumSq / micN) : 0.0, micPeak,
                     (unsigned long)curPackets(), (unsigned long)curDrops(), curN ? curSum / curN : 0.0, curN ? curMin : 0, curMax);
    micSumSq = 0; micN = 0; micPeak = 0; curSum = 0; curN = 0; curMin = 4095; curMax = 0;
    uartWrite((const uint8_t *)l, n);
  }
}

static void printHeader() {
  Serial.printf("# machine_ecg IMU block. MPU-6050 %d Hz, accel +-%d g (%d LSB/g), gyro %.1f LSB/dps, SDA=%d SCL=%d INT=%d\n",
                IMU_RATE_HZ, 2 << IMU_ACCEL_FS_SEL, 16384 >> IMU_ACCEL_FS_SEL, 131.0f / (1 << IMU_GYRO_FS_SEL),
                PIN_I2C_SDA, PIN_I2C_SCL, PIN_MPU_INT);
  Serial.println("# columns: t_us,ax,ay,az,gx,gy,gz (raw counts). Commands: S start, X stop, T text, B binary, P status");
}

static void handleCommand(char c) {
  switch (c) {
    case 'S': case 's': if (!streaming) { imuStart(); streaming = true; } break;
    case 'X': case 'x': if (streaming) { imuStop(); streaming = false; } break;
    case 'T': case 't': binaryMode = false; break;
    case 'B': case 'b': binaryMode = true; break;
    case 'P': case 'p': sendStatus(); break;
    case '?': printHeader(); break;
    default: break;
  }
}

void setup() {
  Serial.setTxBufferSize(16384);   // must come before begin(); gives the host time to catch up
  Serial.begin(115200);            // USB CDC ignores the baud rate
  uint32_t t = millis();
  while (!Serial && millis() - t < 3000) delay(10);
  delay(200);
  printHeader();
  if (!imuBegin()) {
    Serial.println("# ERROR: MPU-6050 not found on I2C (check SDA/SCL, 3V3, GND, address 0x68). Retrying every 2 s.");
    while (!imuBegin()) delay(2000);
  }
  ImuStats s = imuStats();
  Serial.printf("# MPU-6050 found, WHO_AM_I=0x%02X (0x68 expected on a genuine part)\n", s.who_am_i);
  if (!micBegin()) Serial.println("# ERROR: I2S mic init failed");
  else Serial.println("# mic: ICS-43434 16 kHz left slot, SCK=16 WS=18 SD=17");
  if (!tempBegin()) Serial.println("# ERROR: temperature task failed to start");
  else Serial.println("# temp: DS18B20 on 1-Wire, GPIO9, 1 Hz");
  if (!curBegin()) Serial.println("# ERROR: ADC continuous init failed");
  else Serial.println("# current: ACS712 on GPIO10 (ADC1_CH9), 20 kSPS averaged to 4 kSPS");
  bleBegin();
  Serial.println("# BLE advertising as " BLE_DEVICE_NAME);
  imuStart();
  streaming = true;
  lastStat = millis();
}

void loop() {
  while (Serial.available()) handleCommand((char)Serial.read());
  pumpMic(streaming);
  pumpCur(streaming);
  if (!streaming) { delay(5); return; }

  ImuBlock b;
  if (imuReadBlock(b, 25)) {
    bleSendImu(b, seqImu);
    if (binaryMode) sendImuBinary(b, seqImu++);
    else { seqImu++; sendImuText(b); }
  }
  pumpMic(true);
  pumpCur(true);
  pumpTemp();
  if (millis() - lastStat >= 1000) {
    lastStat = millis();
    sendStatus();
  }
}
