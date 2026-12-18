#include <Arduino.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLE2902.h>
#include "config.h"
#include "ble.h"

static BLEServer *server = nullptr;
static BLECharacteristic *imuChar = nullptr;
static BLECharacteristic *micChar = nullptr;
static BLECharacteristic *tempChar = nullptr;
static BLECharacteristic *curChar = nullptr;
static volatile bool connected = false;
static uint32_t sent = 0;

class ServerCb : public BLEServerCallbacks {
  void onConnect(BLEServer *) override { connected = true; }
  void onDisconnect(BLEServer *) override {
    connected = false;
    BLEDevice::startAdvertising();
  }
};

void bleBegin() {
  BLEDevice::init(BLE_DEVICE_NAME);
  BLEDevice::setMTU(247);
  server = BLEDevice::createServer();
  server->setCallbacks(new ServerCb());
  BLEService *svc = server->createService(BLE_SERVICE_UUID);
  imuChar = svc->createCharacteristic(BLE_IMU_CHAR_UUID, BLECharacteristic::PROPERTY_NOTIFY);
  imuChar->addDescriptor(new BLE2902());
  micChar = svc->createCharacteristic(BLE_MIC_CHAR_UUID, BLECharacteristic::PROPERTY_NOTIFY);
  micChar->addDescriptor(new BLE2902());
  tempChar = svc->createCharacteristic(BLE_TEMP_CHAR_UUID, BLECharacteristic::PROPERTY_NOTIFY);
  tempChar->addDescriptor(new BLE2902());
  curChar = svc->createCharacteristic(BLE_CUR_CHAR_UUID, BLECharacteristic::PROPERTY_NOTIFY);
  curChar->addDescriptor(new BLE2902());
  svc->start();
  BLEAdvertising *adv = BLEDevice::getAdvertising();
  adv->addServiceUUID(BLE_SERVICE_UUID);
  adv->setScanResponse(true);
  BLEDevice::startAdvertising();
}

bool bleConnected() { return connected; }
uint32_t bleSent() { return sent; }

void bleSendImu(const ImuBlock &b, uint16_t seq) {
  if (!connected) return;
  uint8_t pkt[BLE_HDR_BYTES + IMU_PKT_SAMPLES * 12];
  pkt[0] = PKT_IMU; pkt[1] = b.flags;
  pkt[2] = seq; pkt[3] = seq >> 8;
  pkt[4] = b.t0_us; pkt[5] = b.t0_us >> 8; pkt[6] = b.t0_us >> 16; pkt[7] = b.t0_us >> 24;
  pkt[8] = IMU_PKT_SAMPLES; pkt[9] = 0;
  uint8_t *p = &pkt[BLE_HDR_BYTES];
  for (int i = 0; i < IMU_PKT_SAMPLES; i++)
    for (int k = 0; k < 6; k++) { uint16_t v = (uint16_t)b.s[i][k]; *p++ = v; *p++ = v >> 8; }
  imuChar->setValue(pkt, sizeof(pkt));
  imuChar->notify();
  sent++;
}

void bleSendMic(const MicPkt &m, uint16_t seq) {
  if (!connected) return;
  uint8_t pkt[BLE_HDR_BYTES + MIC_PKT_SAMPLES * 2];
  pkt[0] = PKT_MIC; pkt[1] = m.flags;
  pkt[2] = seq; pkt[3] = seq >> 8;
  pkt[4] = m.t0_us; pkt[5] = m.t0_us >> 8; pkt[6] = m.t0_us >> 16; pkt[7] = m.t0_us >> 24;
  pkt[8] = MIC_PKT_SAMPLES; pkt[9] = 0;
  uint8_t *p = &pkt[BLE_HDR_BYTES];
  for (int i = 0; i < MIC_PKT_SAMPLES; i++) { uint16_t v = (uint16_t)m.s[i]; *p++ = v; *p++ = v >> 8; }
  micChar->setValue(pkt, sizeof(pkt));
  micChar->notify();
  sent++;
}

void bleSendCur(const CurPkt &c, uint16_t seq) {
  if (!connected) return;
  uint8_t pkt[BLE_HDR_BYTES + CUR_PKT_SAMPLES * 2];
  pkt[0] = PKT_CUR; pkt[1] = c.flags;
  pkt[2] = seq; pkt[3] = seq >> 8;
  pkt[4] = c.t0_us; pkt[5] = c.t0_us >> 8; pkt[6] = c.t0_us >> 16; pkt[7] = c.t0_us >> 24;
  pkt[8] = CUR_PKT_SAMPLES; pkt[9] = 0;
  uint8_t *p = &pkt[BLE_HDR_BYTES];
  for (int i = 0; i < CUR_PKT_SAMPLES; i++) { uint16_t v = c.s[i]; *p++ = v; *p++ = v >> 8; }
  curChar->setValue(pkt, sizeof(pkt));
  curChar->notify();
  sent++;
}

void bleSendTemp(uint32_t t0_us, uint8_t flags, int16_t ds, int16_t die, uint16_t seq) {
  if (!connected) return;
  uint8_t pkt[BLE_HDR_BYTES + 4];
  pkt[0] = PKT_TEMP; pkt[1] = flags;
  pkt[2] = seq; pkt[3] = seq >> 8;
  pkt[4] = t0_us; pkt[5] = t0_us >> 8; pkt[6] = t0_us >> 16; pkt[7] = t0_us >> 24;
  pkt[8] = 2; pkt[9] = 0;
  pkt[10] = (uint16_t)ds; pkt[11] = (uint16_t)ds >> 8;
  pkt[12] = (uint16_t)die; pkt[13] = (uint16_t)die >> 8;
  tempChar->setValue(pkt, sizeof(pkt));
  tempChar->notify();
  sent++;
}
