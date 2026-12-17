"""Single source of truth for the machine_ecg netlist (BUILD_PLAN section 2.4 / 2.1) and schematic layout."""

R8 = 'Resistor_SMD:R_0805_2012Metric'
C8 = 'Capacitor_SMD:C_0805_2012Metric'
PH = 'Connector_PinHeader_2.54mm:PinHeader_1x0%d_P2.54mm_Vertical'

# ref: (lib symbol, value, footprint, schematic x, y, rot, {pin: net}, extra)
# pin keys are pin NUMBERS (strings). Net 'NC' = no-connect flag.
C = {}


def add(ref, sym, val, fp, x, y, rot, pins, dnp=False, note=''):
    x = round(x / 2.54) * 2.54; y = round(y / 2.54) * 2.54
    C[ref] = dict(ref=ref, sym=sym, val=val, fp=fp, x=x, y=y, rot=rot, pins=pins, dnp=dnp, note=note)


# ---------------- MCU -------------------
add('U1', 'GD004-Glyph-S3', 'GD004-Glyph-S3', 'machine_ecg:GD004-Glyph-S3', 110, 130, 0, {
    '1': 'NC', '2': '+3V3', '3': '+3V3', '4': 'GND', '16': 'GND',
    '5': 'SD_CS', '6': 'LED_G', '7': 'I2S_SCK', '8': 'I2S_WS', '9': 'I2S_SD', '10': 'OW_DQ',
    '11': 'SPI_SCK', '12': 'SPI_MOSI', '13': 'SPI_MISO', '14': 'U0RX', '15': 'U0TX',
    '17': 'VBAT', '18': 'NC', '19': 'VBUS', '20': 'BTN', '21': 'BUZ_DRV', '22': 'MPU_INT',
    '23': 'VMID_ADC', '24': 'CT_ADC', '25': 'LED_R', '26': 'NC', '27': 'I2C_SDA', '28': 'I2C_SCL'})
# ---------------- Sensors ---------------
add('U2', 'GY-521_MPU6050', 'GY-521 (MPU-6050)', 'machine_ecg:GY521_1x08', 215, 45, 0, {
    '1': '+3V3', '2': 'GND', '3': 'I2C_SCL', '4': 'I2C_SDA', '5': 'NC', '6': 'NC', '7': 'GND', '8': 'MPU_INT'})
add('C4', 'C', '10uF', C8, 245, 80, 0, {'1': '+3V3', '2': 'GND'})
add('U3', 'GM008-RTC-MCP', 'GM008-RTC-MCP', 'machine_ecg:GM008-RTC-MCP', 290, 50, 0, {
    '1': '+3V3', '2': 'GND', '3': 'NC', '4': 'NC', '5': 'I2C_SDA', '6': 'I2C_SCL'})
add('U4', 'GM003-MicroSD', 'GM003-MicroSD', 'machine_ecg:GM003-MicroSD', 360, 50, 0, {
    '1': '+3V3', '8': 'GND', '3': 'SPI_SCK', '4': 'SPI_MOSI', '5': 'SPI_MISO', '6': 'SD_CS',
    '7': 'NC', '2': 'NC', '9': 'NC'})
add('C6', 'C', '10uF', C8, 340, 95, 0, {'1': '+3V3', '2': 'GND'})
add('R16', 'R', '10k', R8, 385, 95, 0, {'1': '+3V3', '2': 'SD_CS'})
# ---------------- Current front end ----
add('J3', 'Conn_01x02', 'CT (SCT-013) screw terminal', 'TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal', 205, 140, 0, {'1': 'CT_A', '2': 'VMID'})
add('R3', 'R', '2.2k burden', 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal', 245, 140, 90, {'1': 'CT_A', '2': 'VMID'})
add('R4', 'R', '10k', R8, 280, 140, 90, {'1': 'CT_A', '2': 'CT_ADC'})
add('R5', 'R', '10k', R8, 315, 140, 90, {'1': 'VMID', '2': 'VMID_ADC'})
add('R1', 'R', '10k', R8, 250, 175, 0, {'1': '+3V3', '2': 'VMID'})
add('R2', 'R', '10k', R8, 270, 175, 0, {'1': 'VMID', '2': 'GND'})
add('C1', 'C', '10uF', C8, 290, 175, 0, {'1': 'VMID', '2': 'GND'})
add('C2', 'C', '1uF', C8, 310, 175, 0, {'1': 'VMID', '2': 'GND'})
add('TP2', 'TestPoint', 'VMID', 'TestPoint:TestPoint_Pad_D1.5mm', 335, 175, 0, {'1': 'VMID'})
# ---------------- Buzzer ----------------
add('R9', 'R', '470', R8, 205, 220, 90, {'1': 'BUZ_DRV', '2': 'BUZ_G'})
add('R8', 'R', '100k', R8, 235, 240, 0, {'1': 'BUZ_G', '2': 'GND'})
add('Q1', 'Q_NMOS_GSD', 'SI2302', 'Package_TO_SOT_SMD:SOT-23', 270, 230, 0, {'1': 'BUZ_G', '2': 'GND', '3': 'BUZ_N'})
add('D2', 'D', 'M7', 'Diode_SMD:D_SMA', 305, 225, 270, {'1': '+3V3', '2': 'BUZ_N'})
add('BZ1', 'Buzzer', 'Buzzer 12mm', 'Buzzer_Beeper:Buzzer_12x9.5RM7.6', 340, 230, 0, {'1': '+3V3', '2': 'BUZ_N'})
add('C3', 'C', '47uF', 'Capacitor_SMD:C_1206_3216Metric', 370, 240, 0, {'1': '+3V3', '2': 'GND'})
# ---------------- UI --------------------
add('D1', 'LED_RGB_CC', 'RGB LED CC', 'LED_THT:LED_D5.0mm-4_RGB', 150, 235, 0, {'1': 'LED_R_A', '2': 'GND', '3': 'LED_G_A', '4': 'NC'})
add('R10', 'R', '470', R8, 105, 225, 90, {'1': 'LED_R', '2': 'LED_R_A'})
add('R11a', 'R', '470', R8, 105, 240, 90, {'1': 'LED_G', '2': 'LED_G_A'})
add('R11b', 'R', '470', R8, 105, 250, 90, {'1': 'LED_G', '2': 'LED_G_A'})
add('R13', 'R', '10k', R8, 40, 225, 0, {'1': '+3V3', '2': 'BTN'})
add('J6', 'Conn_01x02', 'BUTTON', PH % 2, 40, 255, 0, {'1': 'BTN', '2': 'GND'})
# ---------------- Connectors ------------
add('J4', 'Conn_01x03', 'DS18B20', 'Connector_JST:JST_XH_S3B-XH-A_1x03_P2.50mm_Horizontal', 360, 125, 0, {'1': '+3V3', '2': 'OW_DQ', '3': 'GND'})
add('R6', 'R', '4.7k', R8, 395, 125, 0, {'1': '+3V3', '2': 'OW_DQ'})
add('J5', 'Conn_01x02', 'LiPo', 'Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal', 360, 146, 0, {'1': 'VBAT', '2': 'GND'})
add('TP1', 'TestPoint', 'VBUS', 'TestPoint:TestPoint_Pad_D1.5mm', 395, 146, 0, {'1': 'VBUS'})
add('J7', 'Conn_01x04', 'I2C EXT', PH % 4, 360, 168, 0, {'1': 'GND', '2': '+3V3', '3': 'I2C_SDA', '4': 'I2C_SCL'})
add('R14', 'R', '4.7k DNP', R8, 395, 165, 0, {'1': '+3V3', '2': 'I2C_SDA'}, dnp=True)
add('R15', 'R', '4.7k DNP', R8, 410, 165, 0, {'1': '+3V3', '2': 'I2C_SCL'}, dnp=True)
add('J8', 'Conn_01x04', 'OLED', PH % 4, 360, 192, 0, {'1': 'GND', '2': '+3V3', '3': 'I2C_SCL', '4': 'I2C_SDA'})
add('J9', 'Conn_01x06', 'MIC', PH % 6, 360, 218, 0, {'1': '+3V3', '2': 'I2S_SCK', '3': 'I2S_SD', '4': 'I2S_WS', '5': 'GND', '6': 'GND'})
add('C5', 'C', '1uF', C8, 395, 215, 0, {'1': '+3V3', '2': 'GND'})
add('R7', 'R', '100k', R8, 405, 232, 0, {'1': 'I2S_SD', '2': 'GND'})
add('J10', 'Conn_01x03', 'UART', PH % 3, 360, 244, 0, {'1': 'U0TX', '2': 'U0RX', '3': 'GND'})
for i, (x, y) in enumerate([(30, 275), (50, 275), (70, 275), (90, 275)], 1):
    add('H%d' % i, 'MountingHole', 'M3', 'MountingHole:MountingHole_3.2mm_M3', x, y, 0, {})

# Plan placement (PCB, plan frame: origin bottom-left, +y up).  (x, y, rot, side)
PLACE = {
    'U1': (27.5, 45.2, 0, 'F'),
    'U2': (18.0, 17.0, 0, 'F'),
    'U3': (44.0, 19.0, 0, 'F'),
    'U4': (72.0, 19.0, 0, 'F'),
    'J3': (89.0, 37.0, 90, 'F'),
    'J4': (89.0, 49.0, 90, 'F'),
    'BZ1': (70.0, 37.0, 0, 'F'),
    'D1': (68.0, 56.0, 0, 'F'),
    'J6': (84.0, 42.0, 90, 'F'),
    'J7': (3.5, 13.0, 0, 'F'),     # 1x4 column, set in gen_pcb (x=3.5, y 13..20.6)
    'J10': (3.5, 24.0, 0, 'F'),
    'J8': (76.2, 57.0, 270, 'F'),
    'J9': (64.5, 61.5, 270, 'F'),
    'J5': (29.0, 45.0, 0, 'B'),
    'R3': (80.0, 30.5, 0, 'F'),
    'TP1': (20.0, 40.0, 0, 'F'),
    'TP2': (33.0, 44.0, 0, 'F'),
}
