Status: draft

# Task card A9a: First reading stored

> **For Kayden at the bench, and for Claude Code:** this card is complete by itself; you do not need the spec. Text under a "Spec" heading is copied word for word from `docs/Sprout Master Specification v3.md`, and its section number lets a reviewer check it. The "Hands-on steps" are for the person at the bench; the code steps are for the coding agent. Build only what this card asks for. Change only the files in section 5. When the card does not answer something, do not guess: see section 9. **Do not start while the first line of this card says `Status: draft`.**

## 1. Header

**Owner:** Kayden

- **Checkpoint:** A9a, First reading stored (spec 3.5)
- **Due:** week of 30 Nov
- **Branch:** `a9a-first-reading`
- **Pull request title:** `A9a: First reading stored`

## 2. Done when

Copied word for word from the spec's checkpoint table (3.5):

> First real reading in MySQL by Fri 4 Dec; the G2 network test repeated against the live server

It is part of the Fri 4 Dec milestone (spec 4.1): "a real stake reading is stored".

## 3. Depends on

**Must be done before this card can pass:**

- **B16, live server on Oracle Cloud (Kayden; no pull request yet):** the API, MySQL and the tunnel run on the Oracle machine, under the real hostname. **The hostname is Open Q19** (placeholder: the server's Tailscale Funnel address, `https://<machine>.<tailnet>.ts.net`).
- **B3, ingest endpoint (Eli; no pull request yet):** `POST /api/readings` stores the reading.
- **B5, config reply (Eli; no pull request yet):** the 200 reply carries the config. B3's safe placeholder config also replies 200, so this card can pass on B3 alone if B5 is late. Say which one answered in the pull request.
- **B17, provisioning tools (Eli; pull request #11, open):** `create_device` makes this stake's `devices` row on the live server and prints its serial, device key and claim code once.
- **A2 (network, done), A3 (sensors) and A4 (battery)** on the bench, so the reading is real.

**Can it start right away? No.** The test program can be written now, but nothing can be stored until B16, B3 and B17 are live.

## 4. What to build

**In plain words.** Two things on the real server, through the real HTTPS address:

1. **Repeat G2 against the live server.** The same network test as A2 (connect, DNS, TLS, POST, each timed), but POSTing to `https://<hostname>/api/readings` with this stake's device key. G2 needs a 2xx reply. A POST with a valid key and an **empty batch** gets 200 with the config (7.4 step 4: "Always send at least one POST, even an empty one, so a fresh config arrives"), and stores nothing.
2. **Store the first real reading.**
   - Take one real reading on the bench: moisture raw, lux, battery and float, the same way as A3, A4 and A7.
   - POST it as one item in the exact 8.1 shape.
   - Check that it is in MySQL on the server.

**Which program does it** (question 1 in section 9):

- If **A8.6 (sync) has merged**, use the real stake firmware: it does both on its own at the first sync, or at a button press.
- Otherwise add a small one-shot test program, `live_test`, described below. It reuses `net_test`'s timing and certificate code, and A3, A4 and A7's reading code.

### The test program, if A8.6 hasn't merged (for the coding agent)

`live_test`, following "How a bench test program is added" below:

1. **The first line of `setup()` drives D10 LOW** (7.1).
2. **Secrets.** The serial, device key and server URL come from `include/secrets.h`, which is never committed. Add three placeholder lines to `include/secrets.example.h`, with fake values:
   - `DEVICE_SERIAL "SPROUT-000"`;
   - `DEVICE_KEY "0000..."`;
   - `SERVER_URL "https://sprout.example.com"`.

   Never print the key.
3. **G2 repeat:**
   - connect with WiFiMulti, timed exactly as `net_test` does;
   - set the clock by NTP;
   - POST `{ serial, firmware_version, sent_time, sent_boot_id, sent_uptime_s, dropped_count: 0, readings: [], events: [] }` to `SERVER_URL + "/api/readings"`, with `Authorization: Bearer <key>`;
   - print connect, DNS, TLS and POST times, the status code and the config reply;
   - print `G2 PASS` on a 2xx with the IP within 10 s.
4. **First reading:**
   - take one reading (A3's moisture: D3, 100 ms, median of 5; the BH1750 lux; A4's battery, 16-sample mean × 2 × `BATT_CAL`; A7's float, with the pull-up only while reading);
   - POST it as one 8.1 reading with `time_status` "synced" and `device_time` from NTP;
   - `moisture_pct` is null with `sensor_fault` false, because the stake has no calibration yet (7.1: without `dry_raw` and `wet_raw`, `moisture_pct` is null);
   - `soil_temp_c` is null;
   - print the status code and the reply.
5. **The reading's id** must never clash with the stake firmware's later ids, or the server would silently ignore the real reading as a repeat (10.1 step 4). See question 2.
6. The version line `live_test 1.0` at start-up. It runs once, then waits for the reset button to run again.

### Hands-on steps (for Kayden)

1. [ ] **Create the stake on the live server:** run B17's `create_device` there (with Claude Code over SSH). Copy the serial and device key into `include/secrets.h`, never into any committed file. Put the claim code on a sticker on the stake (10.8).
2. [ ] **Put the live address in `secrets.h`:** `https://<machine>.<tailnet>.ts.net` (Q19). Use the fixed Funnel address, never a temporary one (5.3).
3. [ ] Flash and open the monitor (commands below). On the **hotspot in the classroom**: record the G2 times and the `G2 PASS` line.
4. [ ] Repeat on **home WiFi**: record the G2 times again.
5. [ ] **First reading:** let it post the reading. Status 200, and a config in the reply.
6. [ ] **Check MySQL on the server** (with Claude Code over SSH):

   ```sql
   SELECT r.reading_id, r.device_time, r.time_status, r.received_at, r.moisture_raw,
          r.moisture_pct, r.lux, r.battery_mv, r.reservoir_low, r.plant_id
   FROM readings r JOIN devices d ON d.id = r.device_id
   WHERE d.serial = '<serial>' ORDER BY r.id;
   ```

   One row, with the values the monitor printed, `plant_id` NULL (the stake isn't set up yet, 8.5), and `devices.last_seen` set. Copy the row into the test log, but not the key.
7. [ ] **reservoir\_low reaches the API** (finishes A7's G12): post once with the jar full and once with the float open, and check `reservoir_low` in the two rows.
8. [ ] **Photos:** the monitor showing `G2 PASS` and the 200, and the query result (no key visible).

### Flash and monitor

```
C:\Users\kayde\.platformio\penv\Scripts\pio.exe run -e live_test -t upload
C:\Users\kayde\.platformio\penv\Scripts\pio.exe device monitor
```

(If A8.6 has merged, use `-e seeed_xiao_esp32c3` instead.)

Both commands run from the `firmware` folder (the one holding `platformio.ini`). If you prefer buttons, pick the environment in VS Code's bottom bar and press **Upload**, then the plug icon for the monitor, exactly as `firmware/README.md` describes for `net_test`. Close the monitor before uploading again, or the port is busy.

**What already exists in the repo (do not rebuild it):**

- `firmware/` is a PlatformIO project (spec 7.9). `firmware/platformio.ini` pins every version: the community pioarduino platform (Arduino-ESP32 core 3.x), board `seeed_xiao_esp32c3`, `monitor_speed = 115200`.
- Three environments exist:
  - `seeed_xiao_esp32c3`: the real stake firmware, `src/main.cpp` (still a placeholder) and `src/logic/` (still empty). Its `build_src_filter` is `+<*> -<net_test/>`.
  - `net_test`: the A2 / G2 network test, `src/net_test/net_test.cpp`, with `build_src_filter = +<net_test/>`.
  - `native`: laptop tests with Unity (`pio test -e native`); `test/test_placeholder/test_main.cpp` is a placeholder.
- `firmware/README.md` explains, for Windows and VS Code with no terminal, how to pick an environment, upload, and open the serial monitor.
- `firmware/include/secrets.example.h` is the template for `secrets.h` (WiFi names and passwords, never committed; `secrets.h` is in `.gitignore`).
- CI (`.github/workflows/ci.yml`) runs `pio test -e native` and builds `net_test` on every pull request.

**How a bench test program is added** (the same pattern as `net_test`):

1. Put the program in its own folder, `firmware/src/<env>/<env>.cpp`.
2. Add `[env:<env>]` to `platformio.ini`, copying `net_test`'s platform, board, framework and monitor speed, with `build_src_filter = +<<env>/>`. Pin any library to an exact version in that environment's `lib_deps`.
3. Add `-<<env>/>` to the stake environment's `build_src_filter`, so the test program never ends up in the stake firmware.
4. Add one step to the `firmware` job in `.github/workflows/ci.yml` that runs `pio run -e <env>`, so CI proves it compiles.
5. Add a short section to `firmware/README.md` saying how to run it and what to read off the serial monitor, in the same plain, no-terminal style as the G2 section.
6. The program prints a version line at start-up (for example `sensor_test 1.0`), so the test log can record exactly what ran.

**Safety (spec 6.10, and 6.3 where it applies). Read before every session at the bench:**

#### Spec 6.10 Breadboard first, then solder

- Breadboard everything you can supervise. Solder and seal only what has to run unattended.
- Keep water and breadboard apart. 3.7 V is harmless to people, but water bridging two contacts can short the lithium cell, the one genuinely hazardous failure here.
- Bench tests use cups, not pots. Power from USB during bench work; leave the battery unplugged except when testing battery behaviour.
- The breadboard phase ends where unattended running begins. Loose friction-fit wires produce data that looks exactly like a sensor bug.
- Solder at home, ventilated, with a fan pushing smoke away. Supervision is confirmed before the first joint (A17, Q25).

#### Spec 6.2 Pin map (DEC-09)

Only D0, D1 and D2 can take analog readings while WiFi is on, and only GPIO0 to GPIO5 (D0 to D3) can wake the chip from deep sleep. That decides the map: moisture and battery take two analog pins, and the button takes D2 so it can wake the stake at any time.

| Pin | GPIO | Part | Notes |
| --- | --- | --- | --- |
| D0 | GPIO2 | Moisture signal (analog) | A boot-sensitive pin, but the sensor is unpowered at boot |
| D1 | GPIO3 | Battery divider (analog) | Two 1 MΩ resistors (6.4) |
| D2 | GPIO4 | Sync button | Deep-sleep wake source. External 10 kΩ pull-up to 3V3; the button connects D2 to ground; wake when D2 reads LOW |
| D3 | GPIO5 | Moisture sensor power | Output; HIGH only during a reading; 10 kΩ to ground so it can't float on during sleep |
| D4 | GPIO6 | Light sensor SDA | I2C |
| D5 | GPIO7 | Light sensor SCL | I2C |
| D6 | GPIO21 | Status LED, through 220 Ω | This is the chip's serial transmit pin. The boot message makes the LED flicker faintly at every wake; that is harmless |
| D7 | GPIO20 | Float switch | The serial receive pin, an input at boot, so a closed switch is safe here. Internal pull-up on only while reading (7.1) |
| D8 | GPIO8 | Empty | Boot pin; leave unconnected |
| D9 | GPIO9 | Empty | Boot pin wired to the board's BOOT button; leave unconnected |
| D10 | GPIO10 | Pump MOSFET gate, through 220 Ω | 10 kΩ from gate to ground holds the pump off at boot |
| 3V3 | — | Light sensor power, button pull-up | Always on; the light sensor sleeps itself |
| BAT+ / BAT− | — | Battery and pump power rail | Raw cell voltage, about 3.7 V |

Why this differs slightly from the map shown in chat: putting the float switch on D6 would short the serial transmit pin to ground during every boot whenever the switch is closed (R-2). Swapping it with the LED fixes that.

Bench-check before soldering (Q6): the stake boots normally with every part connected; the button wakes it from deep sleep; D0 and D1 read correctly with WiFi on; and the LittleFS storage area is big enough (7.5).

#### Spec 5.3 Hostname (Open Q19)

The address is the server's Tailscale Funnel name, https://\<machine>.\<tailnet>.ts.net (the machine's name, then the name of the Tailscale network, or tailnet), known once step 8 of 15.4 is done (B16). Tailscale runs on its free Personal plan, in a Tailscale account in Kayden's name. Funnel works only on the tailnet's own ts.net name and only on ports 443, 8443 and 10000; its TLS certificates are automatic. The address stays fixed unless the machine is renamed, so never rename the machine after a stake is provisioned: the stake's server URL is written into its flash, and a new address means re-provisioning the stake over USB. No domain is bought. Record the address in Q19 before provisioning a real stake (B17, A9a).

#### Spec 7.8 WiFi networks

- The provisioning tool writes up to three networks into wifi\_list: Kayden's phone hotspot, Kayden's home WiFi (needed for breaks) and a spare.
- The firmware tries them through WiFiMulti, a library that connects to whichever listed network is visible.
- Changing a network needs a USB re-provision, not a new firmware build.
- Only WPA2-Personal networks work. School logins and captive portals (sign-in web pages) do not, which is why G2 tests the real networks first.

From spec 7.4 (one sync, step by step):

1. Scan; connect to the first visible network from wifi\_list (WIFI\_TIMEOUT\_S, placeholder 20 s). None: give up until the next slot.
2. Set the clock by NTP (pool.ntp.org, then time.google.com). On success: clock\_known = true, last\_ntp\_at = now.
3. Read sent\_time (null if NTP failed), sent\_boot\_id and sent\_uptime\_s.
4. Send batches of at most BATCH\_MAX (placeholder 48) items, oldest first, HTTP timeout HTTP\_TIMEOUT\_S (placeholder 15 s). Always send at least one POST, even an empty one, so a fresh config arrives. Stop after 60 s of radio time.
5. On HTTP 200: confirm that batch in the buffer, reset dropped\_count to 0, save the config to flash. Anything else: stop and wait for the next slot.

#### Spec 8.1 Stake to server: POST /api/readings

```
POST /api/readings
Authorization: Bearer <device key>
Content-Type: application/json

{
  "serial": "SPROUT-001",
  "firmware_version": "1.0.0",
  "sent_time": "2026-12-08T19:31:04Z",      # null if the clock sync failed
  "sent_boot_id": 17,
  "sent_uptime_s": 106264,
  "dropped_count": 0,
  "readings": [
    {
      "reading_id": "SPROUT-001-000123",
      "boot_id": 17,
      "uptime_s": 86400,
      "device_time": "2026-12-08T14:00:00Z",  # null if unknown
      "time_status": "synced",                 # synced | estimated | unknown
      "moisture_raw": 2025,
      "moisture_pct": 42.5,                    # null without calibration or on a sensor fault
      "lux": 8200,                             # null on a light-sensor error
      "battery_mv": 3810,
      "reservoir_low": false,
      "sensor_fault": false,
      "soil_temp_c": null                      # reserved; always null in v1 (DEC-08)
    }
  ],
  "events": [
    {
      "event_id": "SPROUT-001-E000045",
      "boot_id": 17,
      "uptime_s": 69120,
      "device_time": "2026-12-08T09:12:00Z",
      "time_status": "synced",
      "duration_ms": 8400,
      "trigger": "auto",                       # auto | manual | test
      "request_id": null,                      # the water request a manual watering answers
      "moisture_before": 28.1,                 # null if unknown
      "delivery": "ok"                         # ok | failed | unchecked | refused
    }
  ]
}
```

IDs: reading\_id is the serial, a hyphen, and read\_ctr zero-padded to 6 digits. event\_id is the serial, "-E", and event\_ctr zero-padded to 6 digits. Zero-padding keeps them sortable.

#### Spec 8.2 Server to stake: the config reply

Sent with HTTP 200 only after every item in the batch is safely written, or was already stored. Only then may the stake confirm that batch in its buffer.

```
{
  "moisture_threshold": 30.0,
  "min_interval_hours": 57.6,
  "pump_duration_ms": 8400,
  "window_start_local": "11:30",
  "window_end_local": "12:40",
  "scan_step_min": 10,
  "tz_posix": "PST8PDT,M3.2.0,M11.1.0",  # POSIX time-zone rule the chip understands
  "dry_raw": 2650,                       # null until calibrated: the stake will not water
  "wet_raw": 1180,
  "water_request_id": null,              # an integer when a water-now request is waiting
  "reservoir_pct": 62,                   # estimate; stored, not acted on
  "status": "ok"                         # ok | attention | fault; feeds the LED
}
```

The moisture threshold is the plant's species value and never changes. The minimum interval between waterings starts from the species table and is gradually replaced by a number learned from the pot (section 11). The stake follows orders; it has no idea it is being taught.

From spec 8.3 (field rules):

| Field | Rule | Valid range |
| --- | --- | --- |
| serial | Which stake is talking; must already exist in devices | "SPROUT-" + 3 digits |
| sent\_time, sent\_boot\_id, sent\_uptime\_s | Read just after the clock-sync attempt; the anchor for re-dating (10.1) | sent\_time within 5 min of server time when not null |
| reading\_id, event\_id | Stable unique IDs; re-sending a batch never creates duplicate rows | Format in 8.1 |
| device\_time | UTC time of the measurement, or null if unknown | Not in the future (5 min slack), not older than 90 days |
| moisture\_raw | Raw probe value, always kept | 0 to 4095 |
| moisture\_pct | Calibrated index, not water content | 0 to 100, or null |
| lux | Light in lux; relative only | 0 to 120,000, or null |
| battery\_mv | Calibrated battery voltage in millivolts (3810 = 3.81 V) | 2,500 to 4,500 |
| reservoir\_low | True when the float switch is open | Boolean |
| soil\_temp\_c | Reserved | Always null in v1 |

From spec 8.5 (linking a stake to an account):

3. **Before claiming.** The stake posts as normal. The server stores its readings with no plant (plant\_id null) and replies with no calibration, so the stake never waters. Unknown serials get 401.

From spec 8.7 (security baseline):

- HTTPS for everything over the network. No reusable credential in plain text.
- Each stake has its own random device key, sent as Authorization: Bearer, never committed to the repository, and stored on the server only as a hash (DEC-18). A leaked key is replaced by re-provisioning over USB.
- Credentials stay out of the repository and out of demo screenshots.

From spec 10.8 (provisioning a stake):

- server/scripts/create\_device creates the devices row and prints the serial, a new random device key and a claim code, once. Only hashes are stored.
- Print the claim code on a sticker and stick it on the stake.

From spec 4.1 (milestones):

| Milestone | Date | What must be true | Checkpoints and gates |
| --- | --- | --- | --- |
| Bench done, soldered and sealed; closed loop; dashboard on live data; live server up; first real reading in MySQL | Fri 4 Dec | G2–G19 (G17a only) and G23 pass; a server setting changes the stake's behaviour; the chart shows real data; the live server serves the API over HTTPS with nightly backups; a real stake reading is stored | A2–A12, B5, B6, C2, C3, B16, A9a |

From spec 16.3 (measured on the bench):

| Value | Gate | Stored in |
| --- | --- | --- |
| Network connect and POST time | G2 | Test log; feeds the power budget |

## 5. Files

This card may create or change only these files:

- `firmware/src/live_test/live_test.cpp` (new; only if A8.6 hasn't merged)
- `firmware/include/secrets.example.h` (add the three placeholder lines with fake values; nothing else)
- `firmware/platformio.ini` (add `[env:live_test]` with the certificate bundle and pinned ArduinoJson and BH1750, and add `-<live_test/>` to the stake environment's `build_src_filter`; nothing else)
- `.github/workflows/ci.yml` (add one step that runs `pio run -e live_test`, after the step that copies `secrets.example.h`; nothing else)
- `firmware/README.md` (add a "First reading on the live server (A9a)" section)

## 6. Tests that prove it

**CI:** the `firmware` job builds `live_test` with the example secrets.

**Gate from spec 14 this card repeats** (Kayden runs it; Megan witnesses):

| G | What it proves | Passes when | Due (week of) | v2 # | Eli # |
| --- | --- | --- | --- | --- | --- |
| G2 | It reaches the internet | IP within 10 s and a real HTTPS POST to a test endpoint succeeds on Kayden's hotspot in the classroom and on his home WiFi. Connect, DNS, TLS and POST times recorded for the power budget; repeated against the live server at A9a | 9 Nov | 2 | 2 |

**And the milestone check:** the first real reading is in MySQL on the live server by Fri 4 Dec. The SQL row is the proof. G12's "reservoir\_low reaches the API" is finished here too (step 7).

**Record in the test log.** Spec 3.8: "For every gate the log records date, who ran it, device version, actual measured values and photos where they apply. "Passed" alone is not a record." Megan keeps the log (D2) and witnesses the gates (D5). For each gate in this card, log:

- the date, and who ran it (Kayden) and who witnessed it (Megan);
- the device version: the build (breadboard, perfboard, or boxed stake) and the version line the program printed at start-up;
- **G2 (live), on the hotspot in the classroom and on home WiFi:**
  - connect, DNS, TLS and POST times;
  - the IP time;
  - the status code;
  - the network name. These feed the power budget (16.3).
- **The first reading:**
  - its `reading_id`, `device_time`, `received_at`, `moisture_raw`, `lux`, `battery_mv` and `reservoir_low`;
  - the SQL row;
  - the server's hostname (no keys, no claim code).
- **G12's last clause:** the two rows with `reservoir_low` false and true.

**Where the tests run.** GitHub Actions runs on every pull request. The `firmware` job runs `pio test -e native` (the laptop tests) and builds the test programs; the `server` and `web` jobs run alongside it. **The green check proves the code compiles and the laptop tests pass. The gates are proven only at the bench,** with the numbers recorded in the test log. If a check goes red, open it, copy the exact error text, fix it on the same branch, and push again.

## 7. Pull request

- One pull request for this checkpoint only, titled with its ID first, exactly as in the header above.
- Paste the test output into the pull request description: the `pio test -e native` summary from the passing CI check, and the serial monitor lines that show each gate's numbers.
- Paste the values from "Record in the test log" (section 6) into the description too, so the reviewer sees the same numbers Megan logs.
- If you changed a file that section 5 does not list, add one line saying which file and why.
- List every Stop-and-ask question you hit, and every placeholder value you used (spec section 0 says to use a placeholder as written and flag it).

How to build this card: follow docs/how-we-build.md.

## 8. Standing rules

Copied word for word from spec 3.9:

**Standing rules in every task card:**

- MySQL 8.4 only. Never use Replit's built-in database, SQLite or any other database.
- Never rename, remove or retype a field in section 8 or a column in section 9.
- Change only the files the card lists. Anything else needs a line in the pull request saying why.
- If this spec does not say, stop and ask in the pull request instead of inventing an answer.

## 9. Stop and ask

The spec doesn't answer these. Don't invent an answer: ask in the pull request (owner: Kayden; server questions go to Eli).

1. **Which program.** If A8.6 hasn't merged by Fri 4 Dec, is the one-shot `live_test` acceptable for "first real reading in MySQL"? Or must the first stored reading come from the real stake firmware?
2. **Ids that never clash.** A reading from `live_test` with `reading_id` `SPROUT-001-000001` would make the server ignore the stake firmware's own first reading later (same id, 10.1 step 4). Options:
   - `live_test` uses a counter far above anything the stake will reach (for example 900001);
   - the test rows are deleted before the stake firmware first syncs;
   - this card waits for A8.6.

   Which one? The team plan already clears test rows on the live server before 18 Dec.
3. **The hostname (Q19).** Is Funnel set up (B16, 15.4 step 8) and its address, `https://<machine>.<tailnet>.ts.net`, recorded in Q19? This card can pass only on the fixed Funnel address, never a temporary one (5.3).
4. **G2's POST target.** G2 says "a real HTTPS POST to a test endpoint"; at A9a it is "repeated against the live server". Is an empty-batch POST to `/api/readings` with the device key the right live endpoint (it is the only one a stake may call, 8.4)?
5. **Which stake on the live server.** Is this stake the one that A13, the 72-hour run, and A14, the live plant, will use? If so, its serial and key from step 1 are kept, and the claim code goes on its sticker now.
