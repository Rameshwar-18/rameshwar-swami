# Notes for `DECISIONS.md` (Verified Facts, Numbers & Evidence)

> Reference sheet for writing `DECISIONS.md` in your own words (at most 1.5 pages). All numbers below were directly measured from `pack/` and `flags.csv`.

---

## 1. The Visit (1 hour at 1 station next week)

- **Recommended station:** **S07 — Riverbend Farm** (`lat=40.5975, lon=-105.0212, elev=1525 m`).
- **What is happening:** Anemometer cups cracked and a different-brand spare was fitted on `2025-03-26`. The drop happens abruptly at **`2025-03-26 15:40 UTC`** (`09:40 MDT`), falling from `2.3 km/h` (`15:30`) to `0.3 km/h` (`15:40`) while neighbours averaged `2.9–3.3 km/h`.
- **Neighbour-matched scale factor & uncertainty** (comparing `S07` to lowland median of `S02, S03, S05, S06, S08`):
  - Pre-swap (`n = 3,694`): `S07 mean = 10.82 km/h`, `ref mean = 10.15 km/h`, zero-intercept OLS slope `k = 0.961`, `median(S07/ref) = 1.025`, `r = 0.546`.
  - Post-swap (`n = 2,354`): `S07 mean = 2.27 km/h`, `ref mean = 7.75 km/h`, zero-intercept OLS slope `k = 0.285`, `median(S07/ref) = 0.263`, `r = 0.578`.
  - Scale factor (`old / new`): **`3.37x`** (by OLS slope), **`3.64x`** (by ratio of means), **`3.89x`** (by ratio of medians where `ref >= 3`).
  - Daily implied multiplier post-swap: **median `3.82x`**, **IQR `[3.34, 4.28]`** (full range `3.12` to `6.55`).
  - **Why `exclude` instead of `correct`:** Even though `r` stayed `~0.58` and `3.64x` is close to `1 m/s = 3.6 km/h`, the daily factor spans `3.34–4.28x` (±12–15% uncertainty) and we don't know if it's `m/s` units (`3.60`), a `4:1` pulse constant, or bearing drag.
- **What to check first & 1-hour plan:**
  1. **First check (10 min):** Inspect logger channel configuration for wind units (`m/s` vs `km/h`) and pulse-per-rev calibration constant, plus the spare anemometer's brand/model label.
  2. **Side-by-side handheld check (15 min):** Hold a handheld anemometer next to the mounted cups for 2–3 min against the live logger display; hand-spin cups to check bearing friction.
  3. **Fix (25 min):** Update the logger multiplier if purely a calibration/unit mismatch (recording the exact number for potential back-recovery of `Mar 26–Apr 11`), or fit a matching-brand spare.
  4. **Verify (10 min):** Confirm live 10-min readings match nearby `S03` (~7–8 km/h typical).
- **Why S07 and not the second-best (`S06`, or `S02`):**
  - **S06 (South Hills Fire Station)** rebooted after a flat battery on `2025-03-24` onto local MDT (`-21,600 s = -6.0 h` behind UTC), confirmed independently by **both**:
    1. GPS NMEA `$GPRMC` (`n = 554` pre-reboot mean `+0.9 s`; `n = 436` post-reboot mean **`-21,599.1 s`**, range `-21600` to `-21598 s`).
    2. Solar noon from `ghi_wm2` (vs expected `18.99 h UTC` at `lon = -104.9171`): `24` clear days pre-reboot median = **`19.13 h`** (`+0.14 h`); `19` clear days post-reboot median = **`12.99 h`** (**`-6.00 h`**).
    - Because all 7 sensors still read cleanly and GPS logs UTC every hour, `+6 h` software shift recovers 100% of S06 data, and the local volunteer can switch the clock back to UTC by phone.
  - **S02 (North Mesa School)** swapped an uncalibrated spare pressure board at **`2025-03-21 17:20 UTC`**:
    - Log says `"around 11 am"` — Colorado is on **MDT (`UTC - 6`)** after March 9 DST, so `11:20 AM MDT = 17:20 UTC`! S02's GPS NMEA on Mar 21 shows `0.0–2.0 s` clock offset (true UTC).
    - 10-min raw data confirms zero step at `11:00 UTC` (`S02-S03 = -10.9 hPa`), then an instant `+6.5 hPa` jump between `17:10` (`836.0 hPa`, `S02-S03 = -9.9`) and `17:20` (`842.5 hPa`, `S02-S03 = -3.4`); overall persistent shift vs neighbours = **`+6.30 hPa`**. Because pressure varies smoothly (`std < 0.8 hPa` vs `S03`), subtracting `6.30 hPa` in software is safe until a calibration kit visit.

---

## 2. Least Certain Flag & Evidence Each Way

### Primary candidate: `S04` `temp_c` — `daytime_radiation_bias` (`action = keep`, automated split `2025-03-20`, log event `2025-03-15`)
- **What the raw data shows:**
  - *Why did a white post/fence make it WARMER, not cooler?* Painting the shield louvers white reflects solar heat off the shield; painting the **surrounding fence and post** bright white raises nearby albedo, bouncing extra shortwave sunlight upward/sideways into the passive shield.
  - *Exact timing, sign, and day-only nature:* Comparing `S04` to elevation-adjusted neighbours (`6.5 °C / 1000 m`):
    - **Starts right after March 15:** `Mar 15` sunny residual = `+0.72 °C` -> `Mar 16` = `+2.40 °C`, `Mar 21` = `+2.79 °C`, climbing to `+3.5 to +6.5 °C` on clear April days. (Unweighted L1/L2 changepoint splits at `2025-03-20` because Mar 18–19 were cooler/mixed).
    - **Sunny hours (`GHI > 400 W/m²`):** **`+0.73 °C` (pre-Mar 15) -> `+2.82 °C` (post-Mar 15)** (`+2.09 °C` shift). By UTC hour, `15:00–22:00 UTC` (`9am–4pm MDT`) warms **`+1.44 to +2.12 °C`** (and **`+3.4 to +3.9 °C`** in April). Every other lowland station changed by only `-0.33 to +0.50 °C`.
    - **Nighttime (`GHI == 0`):** **`+0.79 °C` -> `+1.00 °C`** (`+0.21 °C` — hours `04:00–13:00 UTC` stayed within `-0.17 to +0.17 °C` until sunrise!).
    - **24-hour mean:** `+0.82 °C` -> `+1.61 °C` (`+0.79 °C` net shift).
- **Evidence for `keep` (current call):** Nighttime and overcast readings are completely unbiased (`+0.21 °C`), `flags.csv` operates per contiguous `[start_utc, end_utc]` block (excluding all of `temp_c` after Mar 15 would discard ~55% valid nighttime/morning data), and there is no single constant offset to `correct` because radiative heating grows with April solar elevation (`+1.5 -> +6.5 °C`).
- **Evidence for `exclude` (sunny daytime hours / post-Mar 15):** Afternoon highs (`15–22 UTC`) run `+2 to +4 °C` hot in late March and `+4 to +6.5 °C` hot in April — clearly corrupting daily max temperature and spring warming trend.
- **Single piece of information that would settle it:** A 1-hour paired check on a clear afternoon using an aspirated/shaded reference thermometer beside `S04`'s shield (or a photo of how close the white fence/post sits to the shield).

### Secondary candidate: `S07` `wind_kmh` — `wind_sensor_shift` (`action = exclude`, starting `2025-03-26 15:40`)
- **Evidence for `exclude`:** Daily implied multiplier spans `3.34–4.28x` (IQR) with `r = 0.58`; without the spare brand's pulse constant, picking `3.60x` (`m/s -> km/h`) vs `3.82x` risks a 10–15% systematic bias.
- **Evidence for `correct`:** Pre/post correlation with lowland neighbours actually held steady (`0.546 -> 0.578`), proving the cups spin cleanly and scale linearly (~`3.64x` by mean ratio).
- **Single piece of information that would settle it:** Reading the anemometer model / logger scaling factor on site (or 2-minute handheld wind meter check).

---

## 3. Where the AI Was Wrong (Real Moments From This Session)

1. **Filtering out "impossible" GPS clock offsets hid S06's 6-hour timezone jump:**
   - Initial script filtered `if abs(offset) < 7200` ("ignore clearly wrong parses") and took one global median -> reported `S06: clock offset median=1.0s`, completely missing `-21,599 s (-6.0 h)` after Mar 24. Caught by checking S06's `17:50` early end time, backward row jump, and unfiltered NMEA offsets.
2. **Proposing `correct` (clip to 100%) for S05's `rh_pct > 100`:**
   - First `checker.py` wrote `"clip to 100 — saturation is real but value > 100 is not"`. Cross-checking `S02` on `2025-03-10` showed `S05` reading `103–105%` at `20.8 °C` and `755 W/m²` while `S02` averaged `30.6% RH` -> had to be `exclude`, not `correct`.
3. **UTC-day GHI grouping & trailing-window wind lag:**
   - Grouping GHI by UTC date wrapped Colorado sunset (`00:00–01:30 UTC`) onto the start of the UTC day, biasing solar noon `-23 min` early (fixed by grouping by local solar day `utc + lon/15 h`). And an 18-interval trailing window in `check_wind_shift` initially placed S07's drop 100 min late (`17:20` instead of the true `15:40` drop).

---

## 4. Next Year (500 Unattended Stations)

- **Change:** Use **spatial k-nearest neighbours** (e.g. 5–8 stations within 50 km and ±400 m elevation) instead of whole-network median; add severity tiers (`critical` outage/offline vs `warning` sensor drift vs `info` real extreme); parallelize per station.
- **Drop:** Suppress routine `keep` storm/cold alerts (`real_wind_storm`, `real_cold_snap`) from human review queues; move subtle siting shifts (`daytime_radiation_bias`) to monthly audits.
- **Refuse to automate:** Auto-rescaling wind speeds (`S07`) without hardware confirmation; overwriting raw files; auto-editing `stations.csv` coordinates without human sign-off.

---

## 5. By Hand: S04 Solar Noon on 20 March 2025

- **From `pack/stations.csv`:** `S04` (Foothills Community Garden): `lat = 39.754° N`, `lon = -105.146°` (`105.146° W`), `elevation = 1763 m`.
- **Rough working:**
  1. Earth rotates `360° / 24 h = 15°/hour` (`4 min/degree`).
  2. `105.146° W / 15°/h = 7.0097 h ≈ 7 h 01 min` west of Greenwich (`0°`).
  3. Local Mean Noon = `12:00 + 7 h 01 min = 19:01 UTC`.
  4. On March 20 (equinox), Equation of Time is roughly `-7.5 min` (apparent sun trails mean sun), giving true solar noon ≈ **`19:08 UTC`** (`12:08 MST` / `13:08 MDT`).
- **Observed in `S04.csv` on `2025-03-20`:** Peak `ghi_wm2 = 830 W/m²` at `19:40 UTC`; median clear-day solar-day centroid across 6 weeks = `19:04 UTC` (`+3.1 min` vs `19:01 UTC`).
- **Why it is useful:** Independent, GPS-free physical clock & longitude sanity check (immediately catches a `-6 h` local-time reset like S06's `13:00 UTC` solar noon even if NMEA logs are absent).
