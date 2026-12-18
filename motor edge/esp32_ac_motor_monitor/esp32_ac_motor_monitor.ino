#include <OneWire.h>
#include <DallasTemperature.h>

// Sensor pins
const int TEMP_PIN = 4;
const int VIB_AO_PIN = 35;
const int VIB_DO_PIN = 27;
const int ACS_PIN = 34;

// L298N pins
const int IN1_PIN = 26;
const int IN2_PIN = 25;
const int ENA_PIN = 14;

// ACS712 sensitivity
// 5A = 185, 20A = 100, 30A = 66 mV/A
const float ACS_SENSITIVITY_MV_PER_A = 100.0;

// For 10k top + 20k bottom voltage divider
const float DIVIDER_FACTOR = 1.5;

OneWire oneWire(TEMP_PIN);
DallasTemperature tempSensor(&oneWire);

float zeroCurrentVoltage = 2500.0;
bool motorState = false;

void motorOff() {
  digitalWrite(ENA_PIN, LOW);
  digitalWrite(IN1_PIN, LOW);
  digitalWrite(IN2_PIN, LOW);
  motorState = false;
}

void motorOn() {
  digitalWrite(IN1_PIN, HIGH);
  digitalWrite(IN2_PIN, LOW);
  digitalWrite(ENA_PIN, HIGH);
  motorState = true;
}

float readCurrentSensor() {
  unsigned long total = 0;

  for (int i = 0; i < 30; i++) {
    total += analogReadMilliVolts(ACS_PIN);
    delay(2);
  }

  float pinVoltage = total / 30.0;
  return pinVoltage * DIVIDER_FACTOR;
}

void setup() {

  Serial.begin(115200);

  pinMode(VIB_DO_PIN, INPUT);

  pinMode(IN1_PIN, OUTPUT);
  pinMode(IN2_PIN, OUTPUT);
  pinMode(ENA_PIN, OUTPUT);

  motorOff();

  analogReadResolution(12);

  analogSetPinAttenuation(VIB_AO_PIN, ADC_11db);
  analogSetPinAttenuation(ACS_PIN, ADC_11db);

  tempSensor.begin();

  // Motor must remain OFF during calibration
  delay(1500);

  float total = 0;

  for (int i = 0; i < 100; i++) {
    total += readCurrentSensor();
    delay(5);
  }

  zeroCurrentVoltage = total / 100.0;

  Serial.println("time_ms,temp_C,vibration_A0,vibration_D0,current_A,motor_state");
}

void loop() {

  // Commands from Python:
  // 1 = Motor ON
  // 0 = Motor OFF

  while (Serial.available() > 0) {

    char command = Serial.read();

    if (command == '1') {
      motorOn();
    }

    if (command == '0') {
      motorOff();
    }
  }

  static unsigned long lastRead = 0;

  if (millis() - lastRead >= 1000) {

    lastRead = millis();

    // Temperature
    tempSensor.requestTemperatures();

    float temperature =
      tempSensor.getTempCByIndex(0);

    if (temperature == DEVICE_DISCONNECTED_C) {
      temperature = -999.0;
    }

    // Vibration
    int vibrationA0 = analogRead(VIB_AO_PIN);
    int vibrationD0 = digitalRead(VIB_DO_PIN);

    // Current
    float measuredVoltage = readCurrentSensor();

    float current =
      fabs(measuredVoltage - zeroCurrentVoltage)
      / ACS_SENSITIVITY_MV_PER_A;

    // CSV output for Python
    Serial.print(millis());
    Serial.print(",");

    Serial.print(temperature, 2);
    Serial.print(",");

    Serial.print(vibrationA0);
    Serial.print(",");

    Serial.print(vibrationD0);
    Serial.print(",");

    Serial.print(current, 3);
    Serial.print(",");

    Serial.println(motorState ? 1 : 0);
  }
}