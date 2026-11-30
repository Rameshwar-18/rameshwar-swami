# Notes for `DECISIONS.md` (Verified Facts, Numbers & Evidence)

> This file is your reference sheet so you can write `DECISIONS.md` in your own words (at most 1.5 pages). All numbers below were directly measured from `pack/` and `flags.csv`.

---

## 1. The Visit (1 hour at 1 station next week)

- **Recommended station:** **S07 — Riverbend Farm** (`lat=40.5975, lon=-105.0212, elev=1525 m`).
- **What is happening:** Anemometer cups cracked and a different-brand spare was fitted on `2025-03-26` (jump occurs at `15:40–17:20 UTC`, ~`09:40–11:20 MDT`).
  - Before swap: `S07` median wind = **8.6 km/h**, mean = **10.89 km/h**, correlation with `S03` = **0.508**, ratio to neighbour median = **1.05** (`slope = 0.96`).
  - After swap: `S07` median wind = **1.8–1.9 km/h**, mean = **2.28 km/h**, correlation with `S03` = **0.498**, ratio to neighbour median = **0.29** (`slope = 0.28`).
  - Scale drop = **3.43x to 3.71x** (note: `1 m/s = 3.6 km/h`, or a 4:1 pulse-per-rev difference).
- **What to check first & 1-hour plan:**
  1. **First check (10 min):** Inspect logger firmware/channel settings for wind units (`m/s` vs `km/h`) and pulse-per-revolution calibration factor, plus model label on the replacement anemometer.
  2. **Side-by-side handheld check (15 min):** Hold a calibrated handheld anemometer beside the mounted cups for 2–3 min and spin-check bearings for drag.
  3. **Fix (25 min):** Update the logger multiplier if it's purely a pulse/unit factor (and record the exact constant so `Mar 26–Apr 11` can be evaluated for back-correction), or swap to a matching-brand spare if mechanically stiff/incompatible.
  4. **Verify (10 min):** Confirm live 10-min readings track `S03` (~7–8 km/h typical).
- **Why S07 and not the second-best (`S06`, or `S02`):**
  - **S06 (South Hills Fire Station)** had a flat battery on `2025-03-24`, rebooted into local MDT (`-21,600 s = -6.0 h` behind GPS UTC), and GPS didn't auto-reset the logger's timezone. However, **no data is being distorted or lost** — GPS still logs accurate UTC every hour, and shifting post-reboot timestamps by `+6 h` restores `S06` vs `S05` correlations (`GHI r: -0.114 -> +0.985`, `temp r: +0.304 -> +0.946`). A local volunteer can also toggle the clock back to UTC by phone.
  - **S02 (North Mesa School)** has an uncalibrated spare pressure board reading `+6.30 hPa` high since `2025-03-21 17:20 UTC` (`S02 - S03`: `-10.00 hPa` std `0.95` before -> `-3.45 hPa` std `0.84` after; pressure-vs-elevation fit residual `-0.69 hPa` before -> `+5.95 hPa` after). Because pressure varies smoothly across sites (`< 1 hPa` spread), software subtraction (`-6.30 hPa`) is much safer than guessing a wind multiplier on S07 (`r ≈ 0.50`).

---

## 2. Least Certain Flag & Evidence Each Way

Two strong candidates in `flags.csv` (pick the one you want to defend in your 3-min video & `DECISIONS.md`):

### Option A (Recommended): `S04` `temp_c` — `daytime_radiation_bias` (`action = keep`, starting `2025-03-20`, log event `2025-03-15`)
- **What the data shows:** On `2025-03-15`, the garden committee painted the fence and radiation-shield post bright white.
  - Comparing `S04` to lapse-adjusted clean neighbours (`S02, S03, S05`):
    - **Sunny hours (`GHI > 400 W/m²`):** `S04` was `+0.74 °C` before Mar 15, jumping to **`+2.84 °C`** after Mar 15 (**`+2.10 °C`** shift, climbing to `+4 to +6 °C` on clear April afternoons).
    - **Nighttime (`GHI == 0`):** `+0.65 °C` before Mar 15 vs `+0.29 °C` after (`-0.36 °C`, essentially unchanged).
    - **Overall 24-hour mean:** `+0.77 °C` before vs `+1.17 °C` after (`+0.40 °C` net change).
- **Evidence for `keep` (current call):** The 24-hour mean shift is modest (`+0.4 °C`), nighttime temperatures are completely unaffected, and our automated changepoint landed on `2025-03-20` rather than `2025-03-15` because Mar 16–19 had mixed cloud/cooling. A community garden naturally warms relative to open fields as spring sun angles rise.
- **Evidence for `exclude` (or daytime-only exclusion):** On clear afternoons (`GHI > 400`), `+2.1 °C` (and up to `+5 °C` in April) is a classic radiative-heating artifact from high-albedo white paint reflecting sunlight into an unventilated passive shield — which would bias spring daytime-high statistics.
- **Single piece of information that would settle it:** A 1-hour paired comparison on a sunny afternoon using a shaded/aspirated reference thermometer right beside S04's shield (or a photo showing how close the white fence/post is to the shield).

### Option B: `S07` `wind_kmh` — `wind_sensor_shift` (`action = exclude`, starting `2025-03-26 17:20`)
- **Evidence for `exclude`:** We do not know the spare anemometer's brand, pulse constant, or stall speed, and cross-station wind correlation is moderate (`r = 0.50`), so rescaling risks a 10–25% error.
- **Evidence for `correct`:** `Pre/post` correlation with `S03` is identical (`0.508` vs `0.498`), showing the sensor tracks wind linearly, and the ratio drop (`3.43x–3.71x`) closely matches `1 m/s = 3.6 km/h`.
- **Single piece of information that would settle it:** Reading the anemometer model / logger scaling factor on site (or a 2-minute handheld wind meter check).

---

## 3. Where the AI Was Wrong (Real Moments From This Session)

1. **Filtering out "impossible" GPS clock offsets hid S06's 6-hour timezone jump:**
   - *What happened:* Early exploration code wrote `if abs(offset) < 7200: offsets.append(offset)` to "ignore clearly wrong parses" and took a single median per station, reporting `S06: clock offset median=1.0s`.
   - *How it was caught:* Inspecting S06's CSV end timestamp (`2025-04-11 17:50` instead of `23:50`), its backward row jump at row 3409 (`16:00 -> 10:10`), and running unfiltered NMEA offsets revealed 439 fixes at `-21,599 s (-6.0 h)` starting `2025-03-24 11:00` — local MDT after battery reboot.
2. **Proposing `correct` (clip to 100%) for S05's `rh_pct > 100`:**
   - *What happened:* First `checker.py` wrote `"clip to 100 — saturation is real but value > 100 is not"` with `action = "correct"`.
   - *How it was caught:* Cross-checking `S05` against `S02` on `2025-03-10` showed `S05` reading `103–105%` all day at `20.8 °C` and `755 W/m²` sunlight while `S02` averaged `30.6% RH`. The sensor was stuck wet/faulted during dry sunny weather — clipping to 100% would fabricate saturated humidity, so it had to be `exclude`.
3. **Grouping GHI by UTC date biased solar noon 23 min early; unadjusted pressure median caused 118 false step flags:**
   - *What happened:* (a) Grouping Colorado data (`UTC-7/6`) by UTC calendar date wrapped `00:00–01:30 UTC` sunset tails onto the beginning of the UTC day, shifting GHI centroid to `18:37 UTC` instead of `19:08 UTC`. Shifting to local solar day (`utc + lon/15 h`) fixed all clean stations to within ±7 min. (b) Subtracting raw neighbour median pressure caused 5–7 hPa jumps across *other* stations whenever `S08` had a gap (`Mar 16–18`) or `S02` shifted; switching to 10-min differences + matched-window +/-3d persistence isolated only `S02`.

---

## 4. Next Year (500 Unattended Stations)

- **Change:** Replace "all-other-stations median" with **spatial k-nearest neighbours** (e.g., 5–8 closest stations within ~50 km and ±400 m elevation), because across 500 sites storm fronts and air masses won't be simultaneous. Vectorize/parallelize per-station checks. Add automated severity tiers (`critical` outage/offline > `warning` sensor drift > `info` real extreme) so humans only triage critical alerts.
- **Drop / relax:** Drop automatic `keep` flags for individual real storms/cold snaps (`real_wind_storm`, `real_cold_snap`) from the alert queue—log them silently or suppress unless out-of-range, otherwise 500 stations will flood the inbox every windy week. Also drop subtle multi-week siting drift flags like `daytime_radiation_bias` from daily paging (move to monthly siting audit).
- **Refuse to automate:**
  1. Auto-multiplying/rescaling wind speeds (`S07`) without a human checking hardware/units.
  2. Auto-deleting or permanently overwriting raw files (always keep raw immutable, write flags/cleaned outputs separately).
  3. Auto-adjusting `stations.csv` coordinates or elevation without human sign-off (in case the GPS receiver, not the install sheet, was swapped or drifted).

---

## 5. By Hand: S04 Solar Noon on 20 March 2025

- **From `pack/stations.csv`:** `S04` (Foothills Community Garden): `lat = 39.754° N`, `lon = -105.146°` (`105.146° W`), `elevation = 1763 m`.
- **Rough working (in a few lines):**
  1. Earth rotates `360°` in `24 hours`, which is `15° per hour` (`4 minutes per degree`).
  2. Time offset from Prime Meridian (`0°`): `105.146° / 15°/h = 7.0097 hours ≈ 7 h 00 min 35 s` west of Greenwich.
  3. Because `S04` is west of Greenwich, solar noon happens *after* `12:00 UTC`: `12:00 + 7 h 01 min = 19:01 UTC` (local mean noon).
  4. *(Optional precision check)* On the March 20 equinox, the Equation of Time is roughly `-7.5 minutes` (apparent sun trails mean sun by ~7.5 min), putting true solar noon at about **`19:08 UTC`** (`12:08 MST` / `13:08 MDT`).
- **Measured in `S04.csv` on `2025-03-20`:** Peak `ghi_wm2` = `830 W/m²` at `19:40 UTC` (mild midday cloud fluctuations at 17:40–18:40), and median clear-day GHI solar-day centroid across the 6 weeks = `19:04 UTC` (`+3.1 min` from `19:00.6 UTC`).
- **What it is useful for here:** It gives an **independent, GPS-free physical clock & longitude sanity check**. Even if NMEA GPS logs were missing or corrupted, a station whose solar noon sits near `13:00 UTC` instead of `19:01 UTC` (like `S06` after March 24) is immediately revealed to be logged in local Mountain Time (`UTC-6`) rather than `UTC`.
