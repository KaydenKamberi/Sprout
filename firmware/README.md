# Sprout firmware

This folder holds the code for the Seeed XIAO ESP32-C3 board. It has three PlatformIO
environments (spec 7.9):

| Environment | What it is |
| --- | --- |
| `seeed_xiao_esp32c3` | The real stake firmware (`src/main.cpp`, `src/logic/`). The default. |
| `net_test` | The checkpoint A2 / gate G2 network test (`src/net_test/net_test.cpp`). A separate program. |
| `native` | Laptop tests for `src/logic/`. GitHub runs them on every pull request. |

## Running the G2 network test (Windows, VS Code + PlatformIO, no terminal)

The test connects to your WiFi, makes a real HTTPS POST every 60 seconds and prints how long
each step took (spec 14, G2). **G2 PASS** means the board had an IP address within 10 s and
the server replied with a 2xx status.

### 1. Open the firmware folder

In VS Code choose **File > Open Folder…** and pick the **`firmware`** folder inside Sprout
(not the whole Sprout folder). PlatformIO only finds the project when `platformio.ini` sits at
the top of the opened folder.

### 2. Make your secrets.h

WiFi names, passwords and the test address live in `include/secrets.h`. That file is never put
on GitHub (it's listed in `.gitignore`), so you make your own copy from the example:

1. In the Explorer panel on the left, open the `include` folder.
2. Right-click `secrets.example.h` and choose **Copy**.
3. Right-click the `include` folder and choose **Paste**. You get `secrets.example copy.h`.
4. Right-click the copy, choose **Rename**, and name it exactly `secrets.h`.
5. Open `secrets.h` and fill in, between the double quotes:
   - `WIFI_1_SSID` / `WIFI_1_PASSWORD`: your phone hotspot's name and password.
   - `WIFI_2_SSID` / `WIFI_2_PASSWORD`: your home WiFi.
   - `WIFI_3_SSID` / `WIFI_3_PASSWORD`: a spare network, or leave both as `""`.
   - `TEST_URL`: where the board sends its report. Easiest: open https://webhook.site in a
     browser, copy **Your unique URL**, and paste it here. Every report then shows up in
     that browser tab.
6. Save with **Ctrl+S**.

Never put real passwords in `secrets.example.h`: that file is on GitHub.

### 3. Pick the net_test environment

In the blue bar along the bottom of VS Code, click the environment name (it says
**Default (firmware)** at first) and choose **env:net_test** from the list at the top.

### 4. Upload

1. Plug the board in with a USB-C cable that carries data (some charging-only cables don't).
2. Click **Upload**: the right-pointing arrow (→) in the bottom bar. The first time, PlatformIO
   downloads its tools, which can take several minutes.
3. Wait for **SUCCESS** in the panel that opens.
4. Press the board's reset button (the tiny button marked **R**).

### 5. Open the Serial Monitor

Click the plug icon in the bottom bar (**Serial Monitor**). The speed (115200 baud) is set
for you. Within a minute you'll see something like:

```
========== G2 attempt 1  (uptime 5 s) ==========
[1/4] WiFi: looking for "My Hotspot" "Home WiFi" (give up after 20 s)
  Connected to "My Hotspot" in 3412 ms. IP 172.20.10.3, signal -52 dBm, channel 6
...
---- attempt 1 summary ----
  connect_ms    : 3412
  ...
G2 PASS
```

Each attempt ends with **G2 PASS** or **G2 FAIL:** and the reason. The `post_ms` of one
attempt goes into the next attempt's report, because the POST time is only known once its
reply has arrived. To run the test somewhere else, just unplug and replug the board there. It
keeps going every 60 seconds until it loses power.

For the G2 record (spec 14), run it on the hotspot in the classroom and on home WiFi, and copy
the summary lines into the shared log.

### If something goes wrong

- **The board only uses 2.4 GHz WiFi.** It can't see 5 GHz networks. On an **iPhone hotspot**,
  go to Settings > Personal Hotspot and turn on **Maximize Compatibility**. When it can't
  connect, the test lists every network the board *can* see, and marks yours with a `*`.
- **School logins and sign-in web pages don't work.** Only networks with a plain WiFi
  password (WPA2-Personal) work.
- **Windows shows "Device Descriptor Request Failed"** (or no port appears): unplug the board,
  hold down the **BOOT** button (marked **B**), plug it back in while still holding it, then let go.
  Click **Upload** again, and press the reset button (**R**) after the upload finishes.
- **The build fails with "secrets.h is missing":** step 2 wasn't finished. The file must be
  named exactly `secrets.h` and sit in the `include` folder.
- **"G2 FAIL: TLS connection failed":** the board couldn't check the server's certificate, or the
  network blocks HTTPS. Try another network or another `TEST_URL`.
- **Upload says the port is busy:** close the Serial Monitor (the bin icon on its panel) and upload again.

## Running the sensor test (A3)

The test reads the moisture sensor and the light sensor every 5 seconds, the same way the real
stake will (spec 7.1), and prints one line each time. You read `dry_raw`, `wet_raw` and the
light levels off these lines for gates G3, G4 and G5. The steps at the bench, and what to record,
are in `tasks/A3.md`.

Before you start: wire the breadboard as `tasks/A3.md` shows, power from USB only, battery
unplugged. This test needs no `secrets.h`.

### 1. Open the firmware folder

Exactly as in step 1 of the G2 section above: **File > Open Folder…** and pick the **`firmware`** folder.

### 2. Pick the sensor_test environment

In the blue bar along the bottom of VS Code, click the environment name and choose
**env:sensor_test** from the list at the top.

### 3. Upload

1. Plug the board in with a USB-C cable that carries data.
2. Click **Upload**: the right-pointing arrow (→) in the bottom bar.
3. Wait for **SUCCESS** in the panel that opens.
4. Press the board's reset button (the tiny button marked **R**).

### 4. Open the Serial Monitor

Click the plug icon in the bottom bar (**Serial Monitor**). The speed (115200 baud) is set for
you. You'll see the version line, then a new line every 5 seconds:

```
sensor_test 1.0
Sprout sensor test (checkpoint A3 / gates G3, G4, G5)
DRY_RAW and WET_RAW are not set (0), so no pct is printed.
sensor_test 1.0 | #1 | raw 2031 2025 2028 2025 2024 -> median 2025 | lux 8200.0
sensor_test 1.0 | #2 | raw 2030 2027 2026 2029 2025 -> median 2027 | lux 8190.8
```

What each part means:

- **`sensor_test 1.0`:** the program's version. Copy it into the test log.
- **`#2`:** the line number, so you can pick out five lines in a row (G4).
- **`raw … -> median …`:** the five moisture samples and their middle value. **The median is
  the number you record:** in dry soil it is `dry_raw`, in soaked soil `wet_raw`. Drier soil
  reads higher.
- **`lux`:** the light level. **`lux null`** means the board couldn't talk to the light sensor:
  check its four wires (VCC to 3V3, GND, SDA to D4, SCL to D5) and press reset.
- **`pct`:** only appears once you have typed your numbers into `DRY_RAW` and `WET_RAW` at the
  top of `src/sensor_test/sensor_test.cpp` and uploaded again (card A3, step 11). Save the file
  with **Ctrl+S** first. If the reading is far outside your dry-to-wet range, you see
  **`SENSOR FAULT`** instead of `pct`.

### If something goes wrong

- **Upload says the port is busy:** close the Serial Monitor (the bin icon on its panel) and
  upload again. Always close it before uploading.
- **The build fails with "DRY_RAW must be larger than WET_RAW":** the two numbers are swapped.
  `DRY_RAW` is the bigger one.
- **No port appears, or Windows shows "Device Descriptor Request Failed":** use the **BOOT**
  button trick from the G2 section above.

## Running the pump test (A5)

The pump test switches the pump MOSFET on pin D10, one key at a time, so you can prove the
switch works with an LED first (gate **G9**) and then run the real pump (gate **G10**). It
**never runs anything by itself**: nothing switches on until you press a key.

| Key | What it does |
| --- | --- |
| `l` | D10 on for 2,000 ms, then off: the G9 LED check |
| `p` | D10 on for 3,000 ms (`PUMP_RUN_MS`), then off: a pump run (G10) |

Every other key is ignored, and a key pressed during a run never makes it longer.

### Safety first (spec 6.3, 6.10). Read before every session at the bench

- **G9 before G10.** Put an LED with its series resistor where the pump goes, and pass G9
  first. Never connect the pump until G9 has passed.
- **For A5, the pump is powered from the XIAO's 5V pin, with the board on USB.** The battery
  stays unplugged. (Kayden's bench decision for A5; battery wiring and pump calibration come
  in later cards.) In the wiring, the "pump rail node" is the XIAO's 5V pin.
- **The parts nobody removes** are fitted from the start, even for the LED check:
  - the 220 Ω resistor from D10 to the MOSFET gate;
  - the 10 kΩ resistor from the gate to ground (it holds the pump off while the board starts);
  - the 1N4007 diode across the pump, **striped end to the pump rail (+)**.
- The IRLZ44N's legs, printed face toward you and legs down, are 1 gate, 2 drain, 3 source.
  All grounds are one common ground.
- **Water and the breadboard stay apart.** The pump stands under water in a cup, with its
  tube into a second cup, well away from the board. Never run the pump dry for more than 2 s.
- The program holds D10 off from its very first line, never runs longer than the 15 s
  runtime cap, and always ends a run with D10 off.

### 1. Pick the pump_test environment

Open the `firmware` folder in VS Code (as in step 1 of the G2 section above). In the blue bar
along the bottom, click the environment name and choose **env:pump_test** from the list at the
top. This program needs no `secrets.h`.

### 2. Upload

1. Plug the board in with a USB-C data cable.
2. Click **Upload**: the right-pointing arrow (→) in the bottom bar.
3. Wait for **SUCCESS** in the panel that opens.

If **Upload** says the port is busy, close the Serial Monitor (the bin icon on its panel) and
click **Upload** again.

### 3. Open the Serial Monitor

1. Click the plug icon in the bottom bar (**Serial Monitor**). The speed (115200 baud) is set
   for you.
2. Press the board's reset button (**R**). You should see:

   ```
   pump_test 1.0
   Sprout pump test (checkpoint A5 / gates G9 and G10). D10 is LOW.
   Press a key (click inside the Serial Monitor panel first):
     l  LED check, D10 HIGH for 2000 ms (G9)
     p  pump run, D10 HIGH for 3000 ms (G10)
   Any other key is ignored.
   ```

   The first line, `pump_test 1.0`, goes in the test log as the version.
3. **Click inside the Serial Monitor panel** before pressing a key, so the key goes to the
   board and not to the file you have open.

### 4. Run it

Press `l` (G9, with the LED in the pump's place) or `p` (G10, with the pump in water). Each run
prints two lines:

```
PUMP ON for 3000 ms (pump run, G10)
PUMP OFF after 3000 ms
```

The LED or pump must switch on at `PUMP ON` and stop cleanly at `PUMP OFF`. Copy these lines,
with your measurements, into the test log (G9: LED fully on and fully off, gate and drain
voltages, no flash at boot; G10: three runs, any board reset, whether the MOSFET got warm).

If you ever see a line starting with `REFUSED:`, the run was longer than the 15 s cap and the
pump was not switched on.

## For maintainers: the certificate bundle

`certs/x509_crt_bundle` holds Mozilla's root certificates in the format ESP-IDF 5.5 reads.
`net_test` embeds it so WiFiClientSecure can check any public HTTPS server's certificate
(certificate checking is never turned off). `certs/make_bundle.py` explains how to rebuild it
when the pinned platform moves to a new ESP-IDF version.
