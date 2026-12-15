// Sprout sensor test program: checkpoint A3, gates G3, G4 and G5 (spec 3.5, 6.3, 6.6, 6.8, 7.1, 14).
//
// NOT the stake firmware. It lives in its own PlatformIO environment (env:sensor_test) and
// reads the moisture and light sensors exactly the way do_reading does (spec 7.1):
//   1. D3 HIGH, wait 100 ms, MOISTURE_SAMPLES analogRead samples on D0, median, D3 LOW.
//   2. One high-resolution one-time BH1750 reading over I2C, or "lux null" on an I2C error.
//      Light is read before anything could light the LED (6.8); this program never uses the LED.
//   3. When DRY_RAW and WET_RAW are both set: the 6.6 percent, or SENSOR FAULT (7.1).
//
// Every 5 s it prints one line on the serial monitor (115200 baud), for example:
//   sensor_test 1.0 | #12 | raw 2031 2025 2028 2025 2024 -> median 2025 | lux 8200.0 | pct 42.5
//
// Setup and use: firmware/README.md.

#include <Arduino.h>
#include <BH1750.h>
#include <Wire.h>

// ---------- calibration (spec 6.6) ----------
// 0 means "not set". Type the medians recorded at the bench here (card A3, step 11).
static const int DRY_RAW = 0;
static const int WET_RAW = 0;

static_assert(DRY_RAW == 0 || WET_RAW == 0 || DRY_RAW > WET_RAW,
              "DRY_RAW must be larger than WET_RAW (spec 6.6: drier reads higher)");

// ---------- constants (spec 7.1, 16.1) ----------
static const char *VERSION_LINE = "sensor_test 1.0";
static const float SANITY_MARGIN = 0.10f;          // of (DRY_RAW - WET_RAW), each side (placeholder)
static const size_t MOISTURE_SAMPLES = 5;          // take the median (placeholder)
static const uint32_t SENSOR_SETTLE_MS = 100;      // sensor settle time (decided)
static const uint32_t READING_PERIOD_MS = 5000;    // one line every 5 s, start to start
static const uint32_t FIRST_READING_DELAY_MS = 3000;  // time to open the serial monitor
static const uint8_t BH1750_ADDRESS = 0x23;        // ADDR pin to ground (6.3)

// ---------- pins (spec 6.2) ----------
static const uint8_t PIN_MOISTURE_SIGNAL = D0;
static const uint8_t PIN_MOISTURE_POWER = D3;
static const uint8_t PIN_LIGHT_SDA = D4;
static const uint8_t PIN_LIGHT_SCL = D5;
static const uint8_t PIN_PUMP_GATE = D10;

static BH1750 lightMeter;
static uint32_t lineNumber = 0;
static uint32_t nextReadingAt = 0;

// ---------- helpers ----------

static int medianOf(const int *samples, size_t count) {
    int sorted[MOISTURE_SAMPLES];
    for (size_t i = 0; i < count; i++) sorted[i] = samples[i];
    for (size_t i = 1; i < count; i++) {  // insertion sort: five values
        int v = sorted[i];
        size_t j = i;
        while (j > 0 && sorted[j - 1] > v) {
            sorted[j] = sorted[j - 1];
            j--;
        }
        sorted[j] = v;
    }
    return sorted[count / 2];
}

// One high-resolution one-time reading. Returns false on an I2C error: never a made-up number.
static bool readLux(float &lux) {
    if (!lightMeter.configure(BH1750::ONE_TIME_HIGH_RES_MODE)) return false;  // starts the measurement
    while (!lightMeter.measurementReady(true)) delay(5);  // at most 180 ms (datasheet maximum)
    float level = lightMeter.readLightLevel();  // the sensor powers itself down afterwards
    if (level < 0) return false;                // -1: I2C read failed, -2: not configured
    lux = level;
    return true;
}

// ---------- Arduino entry points ----------

void setup() {
    pinMode(PIN_PUMP_GATE, OUTPUT); digitalWrite(PIN_PUMP_GATE, LOW);  // pump off, always first (7.1, 7.2)
    pinMode(PIN_MOISTURE_POWER, OUTPUT);
    digitalWrite(PIN_MOISTURE_POWER, LOW);  // moisture sensor unpowered between readings (6.3)

    Serial.begin(115200);
    uint32_t waitStart = millis();
    while (!Serial && millis() - waitStart < 3000) delay(10);  // USB serial needs a moment

    Serial.println("\n");
    Serial.println(VERSION_LINE);
    Serial.println("Sprout sensor test (checkpoint A3 / gates G3, G4, G5)");
    if (DRY_RAW == 0 || WET_RAW == 0) {
        Serial.println("DRY_RAW and WET_RAW are not set (0), so no pct is printed.");
    } else {
        Serial.printf("DRY_RAW %d, WET_RAW %d\n", DRY_RAW, WET_RAW);
    }

    Wire.begin(PIN_LIGHT_SDA, PIN_LIGHT_SCL);
    lightMeter.begin(BH1750::ONE_TIME_HIGH_RES_MODE, BH1750_ADDRESS, &Wire);  // errors show as "lux null"

    nextReadingAt = millis() + FIRST_READING_DELAY_MS;
}

void loop() {
    if ((int32_t)(millis() - nextReadingAt) < 0) {
        delay(10);
        return;
    }
    nextReadingAt += READING_PERIOD_MS;
    lineNumber++;

    // Moisture: powered only during the reading (6.3, 7.1)
    int samples[MOISTURE_SAMPLES];
    digitalWrite(PIN_MOISTURE_POWER, HIGH);
    delay(SENSOR_SETTLE_MS);
    for (size_t i = 0; i < MOISTURE_SAMPLES; i++) samples[i] = analogRead(PIN_MOISTURE_SIGNAL);
    digitalWrite(PIN_MOISTURE_POWER, LOW);
    int raw = medianOf(samples, MOISTURE_SAMPLES);

    // Light: before anything could light the LED (6.8)
    float lux = 0;
    bool luxOk = readLux(lux);

    Serial.printf("%s | #%lu | raw", VERSION_LINE, (unsigned long)lineNumber);
    for (size_t i = 0; i < MOISTURE_SAMPLES; i++) Serial.printf(" %d", samples[i]);
    Serial.printf(" -> median %d | ", raw);
    if (luxOk) {
        Serial.printf("lux %.1f", lux);
    } else {
        Serial.print("lux null");
    }

    // Percent (6.6) and sanity check (7.1), only when both calibration values are set
    if (DRY_RAW != 0 && WET_RAW != 0) {
        float span = (float)(DRY_RAW - WET_RAW);
        float margin = SANITY_MARGIN * span;
        if (raw < WET_RAW - margin || raw > DRY_RAW + margin) {
            Serial.print(" | SENSOR FAULT");
        } else {
            float pct = 100.0f * (DRY_RAW - raw) / span;
            pct = constrain(pct, 0.0f, 100.0f);
            Serial.printf(" | pct %.1f", pct);
        }
    }
    Serial.println();
}
