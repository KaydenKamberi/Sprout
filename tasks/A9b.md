Status: draft

# Task card A9b: Posting to the server

> **For Kayden at the bench, and for Claude Code:** this card is complete by itself; you do not need the spec. Text under a "Spec" heading is copied word for word from `docs/Sprout Master Specification v3.md`, and its section number lets a reviewer check it. The "Hands-on steps" are for the person at the bench; the code steps are for the coding agent. Build only what this card asks for. Change only the files in section 5. When the card does not answer something, do not guess: see section 9. **Do not start while the first line of this card says `Status: draft`.**

## 1. Header

**Owner:** Kayden

- **Checkpoint:** A9b, Posting to the server (spec 3.5)
- **Due:** week of 30 Nov
- **Branch:** `a9b-posting`
- **Pull request title:** `A9b: Posting to the server`

## 2. Done when

Copied word for word from the spec's checkpoint table (3.5):

> Retries make no duplicates; buffering survives power loss (G15, G16)

## 3. Depends on

**Must be merged or done first:**

- **The stake firmware's buffer, time and sync:**
  - A8.3 (offline buffer);
  - A8.4 (time);
  - A8.5 (wake cycle);
  - A8.6 (sync).

  G15 and G16 test the real stake firmware, not a test program.
- **A9a (first reading stored):** the stake exists on the live server and can post.
- **B3, ingest endpoint (Eli; no pull request yet):** deduplication and re-dating on the server (10.1 steps 4 to 7). B3's own tests are the server half of G15 and G16.
- **B16, live server (Kayden; no pull request yet).**
- **For "chart by measurement time":** C3, the chart, on live data, or the same check made with a SQL query (question 3).

**Can it start right away? No.** It waits for A8.6 and A9a.

## 4. What to build

**In plain words.** Two gates on the real stake against the real server:

- **G15:** nothing is lost and nothing is doubled when the network, the power or the buffer misbehaves.
- **G16:** every reading lands at the time it was measured, even when the stake's clock was unsure.

Almost all of the code is already in A8. This card adds only:

1. **A shrunken-buffer test build** for G15's overflow test. It is a test environment, `stake_smallbuf`, that builds the stake firmware with a much smaller readings-file cap (question 1), so the buffer overflows in hours, not 60 days. It never goes on a real stake for normal use.
2. **A clock-drift print** for G16's "24 h drift recorded":
   - at every successful NTP sync, the stake prints to the serial monitor the difference between its own clock just before the sync and the NTP time (question 2);
   - serial output only, no change to what is uploaded or stored.

### Hands-on steps (for Kayden)

**G15, the offline buffer works:**

1. [ ] **Survive sleep:** let the stake run through several hourly wakes with no network (hotspot off). Then turn the network on and press the button. Every reading uploads.
2. [ ] **Survive a reboot:** press the reset button (R) between wakes, with readings waiting. They all upload at the next sync.
3. [ ] **Survive network loss:** hotspot off for a whole day, so the noon window passes with no network. Next day, every reading uploads.
4. [ ] **Pull power mid-cycle:** unplug the battery during a wake (watch the serial monitor; pull it while it is reading or saving). Reconnect. At most the one record being written is lost (7.5). Everything else uploads.
5. [ ] **No duplicates:** after each step, check on the server that each `reading_id` and `event_id` appears once. The column is UNIQUE, so check instead that the counts match the counters with no unexplained gaps:

   ```sql
   SELECT COUNT(*), MIN(r.reading_id), MAX(r.reading_id)
   FROM readings r JOIN devices d ON d.id = r.device_id WHERE d.serial = '<serial>';
   ```

6. [ ] **Re-send:** cut the network right after a POST is sent but before the reply arrives (turn the hotspot off mid-sync). The stake keeps the batch and re-sends it later. The server ignores the repeats, and the counts don't change.
7. [ ] **Overflow with the shrunken buffer:**
   - flash `stake_smallbuf` and keep the stake offline until more files exist than the cap allows;
   - sync: the upload carries `dropped_count` above 0, a `data_gaps` row appears, and the chart shows a labelled gap (or the SQL shows the `data_gaps` row);
   - reflash the normal firmware afterwards.

**G16, timestamps behave:**

8. [ ] **Online and offline readings chart by measurement time:** after steps 1 to 3, the readings that waited offline sit at the hours they were measured, not at the sync time (chart or SQL on `device_time`).
9. [ ] **Estimated times are re-dated:** readings older than 24 h since the last NTP, or from before the first sync after a power-up in the current boot, arrive as estimated or unknown. The server re-dates them to "estimated" with a sensible time (10.1 step 6).
10. [ ] **`received_at` kept:** every row keeps its `received_at` (the sync time) as well as its `device_time`.
11. [ ] **Uptime tracks wall time across several sleeps:** between two NTP syncs a day apart, the change in `uptime_s` matches the change in NTP time. Record both.
12. [ ] **24 h drift:** after 24 hours with no NTP, record the drift line printed at the next sync.

### Flash and monitor

```
C:\Users\kayde\.platformio\penv\Scripts\pio.exe run -e seeed_xiao_esp32c3 -t upload
C:\Users\kayde\.platformio\penv\Scripts\pio.exe run -e stake_smallbuf -t upload
C:\Users\kayde\.platformio\penv\Scripts\pio.exe device monitor
```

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

#### Spec 7.5 Offline buffer (DEC-16)

The stake holds readings until the server confirms it stored them. Between syncs the flash is all there is, so it must survive sleep, reset and power loss.

- **Storage:** LittleFS, the small file system built into the Arduino ESP32 core. It survives power cuts and spreads wear on its own. It uses the board's data partition; confirm its size on the bench (Q6).
- **Readings:** files of 24 records each (about a day), in /r/, named by the first record's counter, e.g. /r/00000123.bin.
- **Events:** one file, /e/events.bin. Events are never deleted by the stake: about 130 a year at 32 bytes is about 4 KB a year.
- **Writing:** open, append one 32-byte record, close. LittleFS commits on close, so a power cut loses at most the record being written.
- **Bookmarks:** acked\_read\_ctr and acked\_event\_ctr in flash are the highest counters the server has confirmed. Uploads send records above them, oldest first.
- **Held back:** an event whose delivery check is still pending is not sent until the check has run (at most 45 min).
- **After an HTTP 200:** move the bookmarks to the highest counters in that batch. Delete any readings file whose last record is at or below acked\_read\_ctr.
- **Full:** at most 60 readings files (1,440 readings, about 60 days). Starting a 61st file deletes the oldest one, and any of its unsent readings are added to dropped\_count. dropped\_count is sent with the next upload, which turns it into a labelled gap on the chart.
- **Interface:** all of this sits behind three functions: buffer\_save(record), buffer\_peek(max) (the oldest unsent records) and buffer\_ack(batch). The laptop unit tests use a fake buffer behind the same functions.

**Record layout (32 bytes, little-endian):**

| Bytes | Reading record | Event record |
| --- | --- | --- |
| 0–3 | read\_ctr (uint32) | event\_ctr (uint32) |
| 4–5 | boot\_id (uint16) | boot\_id (uint16) |
| 6–9 | uptime\_s (uint32) | uptime\_s (uint32) |
| 10–13 | device\_time, Unix seconds UTC (uint32; 0 = unknown) | device\_time (uint32; 0 = unknown) |
| 14–15 | moisture\_raw (uint16) | duration\_ms (uint16) |
| 16–17 | moisture\_pct × 10 (int16; −1 = null) | moisture\_before × 10 (int16; −1 = null) |
| 18 | reserved (0) | trigger: 0 auto, 1 manual, 2 test (uint8) |
| 19 | reserved (0) | delivery: 0 unchecked, 1 ok, 2 failed, 3 refused (uint8) |
| 20–23 | lux (uint32; 0xFFFFFFFF = null) | request\_id (uint32; 0 = none) |
| 24–25 | battery\_mv (uint16) | reserved (0) |
| 26 | flags: bit 0 reservoir\_low, bits 1–2 time\_status (0 synced, 1 estimated, 2 unknown), bit 3 sensor\_fault | flags: bits 1–2 time\_status |
| 27 | CRC-8 of bytes 0–26 | CRC-8 of bytes 0–26 |
| 28–31 | reserved (0) | reserved (0) |

soil\_temp\_c is not stored: it is always null in v1 (DEC-08).

#### Spec 7.6 Time and timestamps (DEC-17)

- Everything is stored in UTC. The stake has no clock battery, so after a power loss it doesn't know the time until it syncs. It flags that rather than inventing precision.
- The clock is set by NTP at every successful sync and keeps running through deep sleep.
- **synced:** the clock was set this boot, within the last 24 hours. **estimated:** set this boot, but more than 24 hours ago. **unknown:** no NTP success since the last power-up.
- Every reading and event also carries boot\_id and uptime\_s (seconds since power-up, from the sleep-proof RTC clock, not the CPU timer, which stops in deep sleep).
- At upload the server re-dates every item from the current boot whose status is estimated or unknown, working back from the sync time (10.1). Those items become "estimated" with a good time and stay usable for learning.
- Under the sync window, readings older than 24 hours (most of every weekend) arrive as estimated. That's expected; the server's re-dating fixes their times.
- Items from a boot that ended before any sync stay unknown, because time spent powered off can't be measured. They are never charted and are excluded from learning.
- G16 measures the real clock drift over 24 hours.

From spec 7.4 (one sync, step by step):

5. On HTTP 200: confirm that batch in the buffer, reset dropped\_count to 0, save the config to flash. Anything else: stop and wait for the next slot.

#### Spec 10.1 Handling POST /api/readings, in this order

1. Look up the stake by serial. Unknown serial, or a key not matching key\_hash → 401. A retired stake is not rejected: it continues below and receives the paused config in 10.2.
2. Validate the body against the schema in 8.1 → 422 on failure.
3. Open one database transaction.
4. **Readings:** an item outside its range in 8.3 is written to reject\_log and skipped. Otherwise insert it with plant\_id = the stake's current plant (NULL if none). A repeated reading\_id is ignored without error.
5. **Events:** same checks. volume\_ml = duration\_ms ÷ 1000 × ml\_per\_s (NULL while ml\_per\_s is unknown). If the event\_id already exists with delivery "unchecked" and the new copy says ok or failed, update delivery only; otherwise ignore the repeat.
6. **Re-date:** for every new item whose boot\_id equals sent\_boot\_id and whose time\_status is unknown or estimated, set device\_time = anchor − (sent\_uptime\_s − uptime\_s) and time\_status = "estimated". anchor is sent\_time, or received\_at when sent\_time is null. Items from earlier boots keep what they had (DEC-17).
7. If dropped\_count > 0, insert a data\_gaps row: gap\_start = the latest stored device\_time for this stake before this batch; gap\_end = the oldest device\_time in this batch.
8. Set devices.last\_seen = received\_at and firmware\_version.
9. Add each new, non-refused event's volume\_ml to plants.ml\_since\_refill.
10. For each new manual event with a request\_id: set that water request's outcome to "delivered" (or "refused" when delivery is refused) and resolved\_at = received\_at.
11. Commit. **Only after the commit succeeds** build the config (10.2) and return 200. If the config carries a water\_request\_id whose sent\_at is empty, set sent\_at = now. If the commit fails, return 503; the stake keeps its buffer and tries again at its next slot.

When a stake is assigned to a plant (claim and setup, or PATCH /api/devices), its earlier readings, events and data gaps with plant\_id NULL get that plant\_id. Nothing recorded before setup is lost.

From spec 8.2:

Sent with HTTP 200 only after every item in the batch is safely written, or was already stored. Only then may the stake confirm that batch in its buffer.

From spec 8.3 (field rules):

| Field | Rule | Valid range |
| --- | --- | --- |
| sent\_time, sent\_boot\_id, sent\_uptime\_s | Read just after the clock-sync attempt; the anchor for re-dating (10.1) | sent\_time within 5 min of server time when not null |
| dropped\_count | Readings lost to a full buffer since the last successful sync; above 0 means the chart draws a labelled gap | 0 or more |
| reading\_id, event\_id | Stable unique IDs; re-sending a batch never creates duplicate rows | Format in 8.1 |
| boot\_id, uptime\_s | Power-up counter and seconds since power-up | 0 or more |
| device\_time | UTC time of the measurement, or null if unknown | Not in the future (5 min slack), not older than 90 days |
| time\_status | synced, estimated or unknown (7.6) | Enum |

From spec 13.3 (how the chart shows it):

- **Chart:** moisture\_pct as a line on a fixed 0–100 axis over 14 days in the owner's time zone, a tick every 2 days. A dashed horizontal line marks the threshold. A vertical marker at each watering, drawn differently for ok and for failed or refused. The line breaks wherever readings are more than 3 hours apart or a gap is reported, and a reported gap is labelled. Estimated times are drawn like the rest; the tooltip says "time estimated". Unknown times are never drawn. A hidden table of the last 24 readings serves screen readers. Colours come from Design's visual system (D3).

From spec 16.1 (firmware constants):

| Constant | Value | Status |
| --- | --- | --- |
| Readings buffer | 60 files of 24 records (about 60 days) | Decided (DEC-16); size Placeholder |
| Events | Never deleted on the stake | Decided (DEC-16) |
| BATCH\_MAX | 48 items per POST; stop after 60 s of radio per sync | Placeholder |
| CLOCK\_FRESH\_H | 24 | Decided (DEC-17) |

From spec 16.3 (measured on the bench):

| Value | Gate | Stored in |
| --- | --- | --- |
| Clock drift | G16 | Test log |

## 5. Files

This card may create or change only these files:

- `firmware/platformio.ini` (add `[env:stake_smallbuf]`: the stake firmware with a build flag that lowers the readings-file cap; nothing else)
- the one firmware constant in `firmware/src/logic/` that holds the readings-file cap, made overridable by that build flag only (the stake environment keeps 60)
- `firmware/src/clock/` (A8.4's module: add the serial-only drift print; nothing else)
- `.github/workflows/ci.yml` (add one step that runs `pio run -e stake_smallbuf`; nothing else)
- `firmware/README.md` (add a "G15 and G16" section)

## 6. Tests that prove it

**Laptop test:** the buffer logic with a cap of 3 files overflows on the 4th, adds the right count to `dropped_count`, and never deletes events (in `test/test_logic/`).

**Gates from spec 14 this card covers** (Kayden runs them; Megan witnesses):

| G | What it proves | Passes when | Due (week of) | v2 # | Eli # |
| --- | --- | --- | --- | --- | --- |
| G15 | The offline buffer works | Readings survive sleep, reboot and network loss; pull power mid-cycle; everything uploads later with no duplicates; overflow tested with a shrunken buffer (dropped\_count and the gap appear) | 30 Nov | 13 | T-18 |
| G16 | Timestamps behave | Online and offline readings chart by measurement time; estimated times are re-dated; received\_at kept; uptime tracks wall time across several sleeps; 24 h drift recorded | 30 Nov | — | T-17 |

**Record in the test log.** Spec 3.8: "For every gate the log records date, who ran it, device version, actual measured values and photos where they apply. "Passed" alone is not a record." Megan keeps the log (D2) and witnesses the gates (D5). For each gate in this card, log:

- the date, and who ran it (Kayden) and who witnessed it (Megan);
- the device version: the build (breadboard, perfboard, or boxed stake) and the version line the program printed at start-up;
- **G15,** for each of steps 1 to 7:
  - what was done and when;
  - the counts before and after;
  - duplicates found (must be none);
  - for the overflow: the cap used, `dropped_count`, the `data_gaps` row and a screenshot of the labelled gap.
- **G16:**
  - a few readings measured offline, with `device_time`, `time_status` and `received_at`, showing they chart at measurement time;
  - the re-dated items;
  - the uptime-against-NTP comparison;
  - **the 24 h drift in seconds** (16.3).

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

The spec doesn't answer these. Don't invent an answer: ask in the pull request (owner: Kayden).

1. **How small is "a shrunken buffer".** G15 says "overflow tested with a shrunken buffer" without a size. Suggested: 3 files of 24 readings (about 3 days offline). Or should the file size shrink as well (for example 3 files of 4 readings), so it overflows within a day?
2. **How drift is measured.** "24 h drift recorded" gives no method. This card prints the stake's own clock against NTP at each sync, after 24 hours without one. Is that the measurement wanted?
3. **"Chart by measurement time" before C3 is live.** If the chart (C3) isn't on live data yet, is a SQL query on `device_time` acceptable evidence?
4. **Pulling power safely.** Step 4 unplugs the battery mid-wake. Is unplugging the JST plug acceptable, or should power be cut another way? (The pump isn't running during a plain reading, so no water is involved.)
5. **Test rows on the live server.** These tests leave many rows under the stake. The team plan clears test rows on the live server before 18 Dec. Confirm they are cleared after G20, not before, so G20's own data stays.
