# Decisions

## 01 The visit

**Station I'd send them to:** S07 (Riverbend Farm).

**First thing they check:** Inspect the logger's wind units (`m/s` or `km/h`), calibration multiplier, and the model label of the replacement anemometer installed on 26 March.

**What they do in the hour:**
1. (10 min) Check logger settings and sensor model.
2. (15 min) Compare the anemometer with a handheld wind meter and inspect the cup bearings.
3. (25 min) Correct the multiplier if it is a confirmed unit or pulse mismatch, or replace an incompatible sensor.
4. (10 min) Monitor live readings and compare them with nearby S03.

**Why this one and not the second-best (S04):** S04 has a daytime temperature bias following the white repaint, reaching +6.5°C in April. However, its daytime temperature readings can already be excluded while retaining reliable night readings. Fixing S04 physically requires moving a buried post or repainting the fence, which needs additional time and approval. S07's wind fault can potentially be resolved within one visit.

**One thing a visit can't fix:** Historical data already lost or corrupted, such as S08's SIM outage, S04's missed storm readings, and S05's stuck humidity readings. A visit improves future measurements but cannot recover weather observations that were never recorded.

## 02 My least certain call

**Flag:** S07 – `wind_kmh` – Exclude (26 March to 11 April 2025).

**Evidence for my choice:** Different methods estimate the wind-speed correction factor between 3.37× and 3.89×. Without confirming the replacement sensor's pulse constant and friction, applying a software correction could introduce a 10–15% bias.

**Evidence against it:** Correlation with nearby stations remained stable, improving from 0.546 to 0.578 after replacement. The mean correction factor of 3.64× is also close to the standard unit conversion of 3.6.

**The one thing that would settle it:** Check the replacement sensor's model and pulse specification, verify the logger's units, and compare its readings with a handheld wind meter.

## 03 Where the AI was wrong

**Moment 1:** The AI reported S06's clock offset as just 1 second.

**How I noticed:** S06's CSV ended six hours early, with a backward timestamp jump at row 3409. Checking the original NMEA data revealed 436 post-reboot GPS fixes with a -6-hour offset.

**Moment 2:** The AI recommended clipping S05 humidity readings above 100% to 100%.

**How I noticed:** On 10 March, S05 recorded 103–105% humidity despite high sunlight and 20.8°C temperatures, while nearby S02 averaged only 30.6%. This indicated faulty measurements, so exclusion was more appropriate than correction.

## 04 Next year, 500 stations

**What I'd change:** Use spatial nearest-neighbour comparisons, selecting 5–8 stations within approximately 50 km and similar elevation. Introduce alert severity levels and process stations in parallel.

**What I'd drop:** Remove routine `keep` events from the human review queue and move slow siting-related drift alerts into monthly reports.

**What I would refuse to automate, and why:** I would not automatically rescale sensor readings without checking the physical hardware, modify original CSV files, or overwrite station coordinates using GPS without human approval. These actions could introduce permanent errors and compromise data integrity.

## 05 By hand: solar noon at S04, 20 March 2025

**Longitude:** -105.146° (105.146° W).

**Hours west of Greenwich:** 105.146 ÷ 15 = approximately 7.01 hours.

**Noon at that longitude:** 12:00 + 7 hours 1 minute = approximately 19:01 UTC.

**Equation of time correction:** Approximately -7 minutes. Since apparent solar time runs behind mean solar time, add approximately 7 minutes.

**Result:** Approximately **19:08 UTC (13:08 MDT)**.

**Why it's useful here:** Solar noon provides a physical clock and longitude cross-check without relying on GPS. A logger incorrectly reset to UTC-6 would show the sunlight peak around 13:00 UTC instead of approximately 19:08 UTC, helping identify clock faults such as S06.
