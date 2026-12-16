"""Single source of truth for the machine_ecg netlist (BUILD_PLAN section 2.4 / 2.1) and schematic layout."""

R8 = 'Resistor_SMD:R_0805_2012Metric'
C8 = 'Capacitor_SMD:C_0805_2012Metric'
RT = 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal'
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
    '5': 'MOT_AIN1', '6': 'LED_G', '7': 'I2S_SCK', '8': 'I2S_WS', '9': 'I2S_SD', '10': 'OW_DQ',
    '11': 'MOT_AIN2', '12': 'MOT_STBY', '13': 'NC', '14': 'NC', '15': 'NC',
    '17': 'NC', '18': 'NC', '19': 'NC', '20': 'NC', '21': 'MOT_PWM', '22': 'MPU_INT',
    '23': 'NC', '24': 'NC', '25': 'LED_R', '26': 'NC', '27': 'I2C_SDA', '28': 'I2C_SCL'})
# ---------------- Sensors ---------------
add('U2', 'GY-521_MPU6050', 'GY-521 (MPU-6050), soldered direct', 'machine_ecg:GY521_1x08', 215, 45, 0, {
    '1': '+3V3', '2': 'GND', '3': 'I2C_SCL', '4': 'I2C_SDA', '5': 'NC', '6': 'NC', '7': 'GND', '8': 'MPU_INT'})
add('J4', 'Conn_01x03', 'DS18B20 probe (3V3, DQ, GND)', PH % 3, 300, 45, 0, {'1': '+3V3', '2': 'OW_DQ', '3': 'GND'})
add('R6', 'R', '2.2k', RT, 340, 45, 90, {'1': '+3V3', '2': 'OW_DQ'})
add('J9', 'Conn_01x06', 'MIC (ICS-43434 on jumpers)', PH % 6, 300, 100, 0, {'1': '+3V3', '2': 'I2S_SCK', '3': 'I2S_SD', '4': 'I2S_WS', '5': 'GND', '6': 'GND'})
add('R7', 'R', '100k', RT, 340, 100, 90, {'1': 'I2S_SD', '2': 'GND'})
# ---------------- Motor driver link ----
add('J11', 'Conn_01x06', 'MOTOR DRIVER (TB6612)', PH % 6, 300, 155, 0, {'1': '+3V3', '2': 'GND', '3': 'MOT_PWM', '4': 'MOT_AIN1', '5': 'MOT_AIN2', '6': 'MOT_STBY'})
add('R8', 'R', '100k', RT, 340, 155, 90, {'1': 'MOT_STBY', '2': 'GND'})
# ---------------- UI --------------------
add('D1', 'LED_RGB_CC', 'RGB LED CC', 'LED_THT:LED_D5.0mm-4_RGB', 300, 210, 0, {'1': 'LED_R', '2': 'LED_K', '3': 'LED_G', '4': 'NC'})
add('R10', 'R', '2.2k (common cathode)', RT, 340, 210, 90, {'1': 'LED_K', '2': 'GND'})
for i, (x, y) in enumerate([(30, 275), (50, 275), (70, 275), (90, 275)], 1):
    add('H%d' % i, 'MountingHole', 'M3', 'MountingHole:MountingHole_3.2mm_M3', x, y, 0, {})
