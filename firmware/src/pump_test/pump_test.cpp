// Sprout pump test program: checkpoint A5, gates G9 and G10 (spec 3.5, 6.3, 7.1, 7.2, 14).
//
// NOT the stake firmware. It lives in its own PlatformIO environment (env:pump_test) and
// only switches the pump MOSFET on D10, one key at a time, from the serial monitor:
//   l  D10 HIGH for 2,000 ms, then LOW: the G9 LED check (an LED in the pump's place).
//   p  D10 HIGH for PUMP_RUN_MS, then LOW: a pump run (G10).
// Every other key is ignored. It never runs anything by itself.
//
// Safety rules (spec 7.1, 7.2; never weakened):
//   1. The very first line of setup() drives D10 LOW.
//   2. PUMP_RUN_MS may never exceed the 15 s runtime cap (DEC-11): the build fails if it does,
//      and a run longer than the cap is refused at run time as well.
//   3. Every run ends with D10 LOW, and prints "PUMP ON" and "PUMP OFF after N ms".
//   4. Keys typed during a run are thrown away; they never extend it or start another one.
//
// Setup and use: firmware/README.md, "Running the pump test (A5)".

#include <Arduino.h>
#include <driver/gpio.h>

// ---------- constants ----------
static const uint32_t PUMP_RUN_MS = 3000;      // the "p" run. 3,000 to start (A5)
static const uint32_t LED_CHECK_MS = 2000;     // the "l" run, G9
static const uint32_t RUNTIME_CAP_MS = 15000;  // spec 7.1 / 7.2, DEC-11: 15 s per activation

static_assert(PUMP_RUN_MS <= 15000, "PUMP_RUN_MS is above the 15 s runtime cap (RUNTIME_CAP_MS, DEC-11)");
static_assert(LED_CHECK_MS <= RUNTIME_CAP_MS, "LED_CHECK_MS is above the 15 s runtime cap");

static const uint8_t PUMP_PIN = D10;  // GPIO10, pump MOSFET gate through 220 ohm (spec 6.2)

static const char *VERSION_LINE = "pump_test 1.0";

// Drives the pump gate LOW. The level is set before the pin becomes an output, so the pin
// can never be driven HIGH on the way.
static void pumpPinLow() {
    gpio_set_level((gpio_num_t)PUMP_PIN, 0);
    pinMode(PUMP_PIN, OUTPUT);
    digitalWrite(PUMP_PIN, LOW);
}

// Throws away every key waiting on the serial port.
static void discardInput() {
    while (Serial.available() > 0) Serial.read();
}

// One run: D10 HIGH for ms, then LOW. Refuses anything above the runtime cap.
static void runPump(uint32_t ms, const char *what) {
    if (ms > RUNTIME_CAP_MS) {
        pumpPinLow();
        Serial.printf("REFUSED: %lu ms is above the %lu ms runtime cap. D10 stays LOW.\n",
                      (unsigned long)ms, (unsigned long)RUNTIME_CAP_MS);
        return;
    }

    Serial.printf("PUMP ON for %lu ms (%s)\n", (unsigned long)ms, what);
    Serial.flush();

    uint32_t start = millis();
    digitalWrite(PUMP_PIN, HIGH);
    while (millis() - start < ms) {
        discardInput();  // a key typed during a run is ignored and never extends it
        delay(1);        // lets the idle task feed the watchdog
    }
    pumpPinLow();
    uint32_t ranMs = millis() - start;

    discardInput();
    Serial.printf("PUMP OFF after %lu ms\n", (unsigned long)ranMs);
}

static void printHelp() {
    Serial.println("Press a key (click inside the Serial Monitor panel first):");
    Serial.printf("  l  LED check, D10 HIGH for %lu ms (G9)\n", (unsigned long)LED_CHECK_MS);
    Serial.printf("  p  pump run, D10 HIGH for %lu ms (G10)\n", (unsigned long)PUMP_RUN_MS);
    Serial.println("Any other key is ignored.");
}

// ---------- Arduino entry points ----------

void setup() {
    pumpPinLow();  // safety rule 1: always the very first line (spec 7.1, 7.2 "Boot state")

    Serial.begin(115200);
    uint32_t waitStart = millis();
    while (!Serial && millis() - waitStart < 3000) delay(10);  // USB serial needs a moment

    Serial.println();
    Serial.println(VERSION_LINE);
    Serial.println("Sprout pump test (checkpoint A5 / gates G9 and G10). D10 is LOW.");
    printHelp();
    discardInput();
}

void loop() {
    if (Serial.available() > 0) {
        int key = Serial.read();
        if (key == 'l') {
            runPump(LED_CHECK_MS, "LED check, G9");
        } else if (key == 'p') {
            runPump(PUMP_RUN_MS, "pump run, G10");
        }
        // every other key is ignored
    }
    delay(1);
}
