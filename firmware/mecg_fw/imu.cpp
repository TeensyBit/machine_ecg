#include "imu.h"
#include <Wire.h>
#include <esp_timer.h>

// MPU-6050 registers
#define R_SMPLRT_DIV   0x19
#define R_CONFIG       0x1A
#define R_GYRO_CONFIG  0x1B
#define R_ACCEL_CONFIG 0x1C
#define R_FIFO_EN      0x23
#define R_INT_ENABLE   0x38
#define R_SIGNAL_RESET 0x68
#define R_USER_CTRL    0x6A
#define R_PWR_MGMT_1   0x6B
#define R_FIFO_CNT_H   0x72
#define R_FIFO_RW      0x74
#define R_WHO_AM_I     0x75

// Timing model: no interrupt is used. The MPU samples at exactly IMU_RATE_HZ from the moment the FIFO is
// enabled, so sample k is stamped  startUs + k * 1e6 / IMU_RATE_HZ  (a forward calculation).
// The FIFO is only polled for data; its fill level is used to detect lost samples, never for timestamps.
static const uint32_t SAMPLE_US       = 1000000UL / IMU_RATE_HZ;
static const uint32_t FIFO_FULL_BYTES = 1008;    // 84 samples (84 ms); at or above this we assume overflow
static const int32_t  DEPTH_TOL       = 12;      // samples; FIFO fill vs elapsed time beyond this = lost/extra data

static uint32_t nextT = 0;                       // timestamp of the next FIFO sample to be read
static bool     pendingGap = false, firstPkt = true, running = false;
static ImuStats st = {};
static uint32_t rateT0 = 0, rateN0 = 0;

static bool wr(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(reg);
  Wire.write(val);
  return Wire.endTransmission() == 0;
}

static bool rd(uint8_t reg, uint8_t *buf, size_t n) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;   // repeated start
  size_t got = Wire.requestFrom((uint8_t)MPU_ADDR, (uint8_t)n);
  if (got != n) return false;
  for (size_t i = 0; i < n; i++) buf[i] = Wire.read();
  return true;
}

bool imuBegin() {
  Wire.setBufferSize(256);                       // default 128 B is too small for 10-sample bursts plus margin
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL, I2C_HZ);
  Wire.setTimeOut(20);

  uint8_t who = 0;
  if (!rd(R_WHO_AM_I, &who, 1)) return false;    // no ACK: wiring, power or address
  st.who_am_i = who;

  if (!wr(R_PWR_MGMT_1, 0x80)) return false;     // device reset
  delay(100);
  wr(R_SIGNAL_RESET, 0x07);                      // reset gyro, accel, temp signal paths
  delay(50);
  wr(R_PWR_MGMT_1, 0x01);                        // wake, clock = gyro X PLL
  delay(50);
  wr(R_INT_ENABLE, 0x00);                        // interrupt output unused
  wr(R_FIFO_EN, 0x00);
  wr(R_USER_CTRL, 0x00);
  wr(R_CONFIG, IMU_DLPF_CFG);                    // DLPF_CFG 1: 1 kHz base rate, accel BW 184 Hz
  wr(R_SMPLRT_DIV, IMU_SMPLRT_DIV);              // 1000 / (1 + 0) = 1000 Hz
  wr(R_GYRO_CONFIG, IMU_GYRO_FS_SEL << 3);
  wr(R_ACCEL_CONFIG, IMU_ACCEL_FS_SEL << 3);
  delay(IMU_SETTLE_MS);                          // settling, nothing is captured yet
  return true;
}

void imuStart() {
  wr(R_FIFO_EN, 0x00);
  wr(R_USER_CTRL, 0x04);                         // FIFO reset
  delay(2);
  wr(R_FIFO_EN, 0x78);                           // accel xyz + gyro xyz into the FIFO (12 B per sample)
  wr(R_USER_CTRL, 0x40);                         // FIFO enable: sampling into the FIFO begins here
  nextT = (uint32_t)esp_timer_get_time();        // t = 0 of the forward timeline
  pendingGap = false;
  firstPkt = true;
  running = true;
  rateT0 = nextT;
  rateN0 = st.samples;
}

void imuStop() {
  running = false;
  wr(R_FIFO_EN, 0x00);
  wr(R_USER_CTRL, 0x00);
}

static void updateRate() {
  uint32_t now = (uint32_t)esp_timer_get_time();
  if (now - rateT0 >= 1000000UL) {
    uint32_t n = st.samples;                     // samples actually read from the FIFO
    st.rate_hz = (float)(n - rateN0) * 1e6f / (float)(now - rateT0);
    rateT0 = now;
    rateN0 = n;
  }
}

// Re-anchor the timeline after samples were lost: FIFO was just reset, so the next sample is ~now.
static void reanchor() {
  nextT = (uint32_t)esp_timer_get_time();
  pendingGap = true;
}

bool imuReadBlock(ImuBlock &out, uint32_t timeout_ms) {
  if (!running) return false;
  updateRate();

  // Poll the FIFO fill until a full block is ready (or the timeout expires).
  uint32_t bytes = 0, tStart = millis();
  for (;;) {
    uint8_t c[2];
    if (!rd(R_FIFO_CNT_H, c, 2)) { pendingGap = true; return false; }
    bytes = ((uint32_t)c[0] << 8) | c[1];
    if (bytes >= FIFO_FULL_BYTES) {              // overflow: sample alignment is no longer trustworthy
      st.overflows++;
      wr(R_USER_CTRL, 0x44);                     // FIFO reset, keep FIFO enabled
      delay(1);
      reanchor();
      return false;
    }
    if (bytes >= (uint32_t)(IMU_PKT_SAMPLES * IMU_SAMPLE_BYTES)) break;
    if (millis() - tStart >= timeout_ms) return false;
    vTaskDelay(1);                               // yield ~1 tick; a block fills every 18 ms
  }

  // Sanity check only: the FIFO fill should match the time elapsed since nextT. Large disagreement = lost data.
  uint32_t inFifo = bytes / IMU_SAMPLE_BYTES;
  int32_t expected = (int32_t)((uint32_t)esp_timer_get_time() - nextT) / (int32_t)SAMPLE_US;
  int32_t d = (int32_t)inFifo - expected;
  if (!firstPkt && (d > DEPTH_TOL || d < -DEPTH_TOL)) {
    st.sync_errors++;
    // Realign to what the FIFO says: the oldest queued sample is (inFifo) samples before now.
    nextT = (uint32_t)esp_timer_get_time() - inFifo * SAMPLE_US;
    pendingGap = true;
  }

  out.t0_us = nextT;
  nextT += IMU_PKT_SAMPLES * SAMPLE_US;
  out.flags = (pendingGap ? FLAG_GAP : 0) | (firstPkt ? FLAG_FIRST : 0);

  // Read 18 samples = 216 B in bursts of 10 samples (120 B) so the I2C buffer is never overrun.
  uint8_t raw[IMU_PKT_SAMPLES * IMU_SAMPLE_BYTES];
  size_t done = 0, total = sizeof(raw);
  while (done < total) {
    size_t n = total - done;
    if (n > 120) n = 120;
    Wire.beginTransmission(MPU_ADDR);
    Wire.write(R_FIFO_RW);
    if (Wire.endTransmission(false) != 0) { pendingGap = true; return false; }
    if (Wire.requestFrom((uint8_t)MPU_ADDR, (uint8_t)n) != n) { pendingGap = true; return false; }
    for (size_t i = 0; i < n; i++) raw[done + i] = Wire.read();
    done += n;
  }
  // FIFO is big-endian, accel xyz then gyro xyz per sample.
  for (int i = 0; i < IMU_PKT_SAMPLES; i++)
    for (int k = 0; k < 6; k++) {
      const uint8_t *p = &raw[i * IMU_SAMPLE_BYTES + k * 2];
      out.s[i][k] = (int16_t)((p[0] << 8) | p[1]);
    }

  st.samples += IMU_PKT_SAMPLES;
  pendingGap = false;
  firstPkt = false;
  return true;
}

ImuStats imuStats() { return st; }

bool imuDieTemp(int16_t &raw) {
  uint8_t b[2];
  if (!rd(0x41, b, 2)) return false;       // TEMP_OUT_H, TEMP_OUT_L
  raw = (int16_t)((b[0] << 8) | b[1]);
  return true;
}
