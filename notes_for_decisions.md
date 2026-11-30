# Notes for `DECISIONS.md` (Verified Facts, Numbers & Evidence)

> Reference sheet for writing `DECISIONS.md` in your own words (at most 1.5 pages). All numbers below were directly measured from `pack/` and `flags.csv`.

---

## 1. The Visit (1 hour at 1 station next week: S07 vs S04 vs S02)

### Head-to-head scoring across the 3 candidates

| Criterion | **S07 — Riverbend Farm** (Wind sensor ~3.6–3.8× low) | **S04 — Foothills Garden** (Daytime temp +2.1 to +6.5 °C warm; funnel already cleared Apr 2) | **S02 — North Mesa School** (Pressure +6.30 hPa step) |
|---|---|---|---|
| **1. How much it hurts the spring summary** | **High:** 100% of wind readings from Mar 26 (`15:40 UTC`) onward are ~3.6–3.8× too low, removing S07 from spring wind statistics. | **Moderate-High:** Sunny/daytime `temp_c` (`GHI > 0`) from Mar 16 onward must be excluded (~55% of hours, losing daily highs), though nighttime lows (`GHI = 0`) are clean. | **Low once adjusted:** Only pressure is offset, and it tracks neighbours steadily (`std 0.84 hPa` vs S03). |
| **2. Needs a visit vs software fix** | **Needs a visit.** Cannot safely fix in software: daily factor spans `3.34–4.28×` (IQR) with `r = 0.58`; unknown whether it's `m/s -> km/h` (`3.60`), a `4:1` pulse constant, or bearing drag. | **Needs physical site work to fix permanently.** Linear irradiance correction failed held-out April validation (`Mar 16–31` train `R² = 0.104`; `Apr 1–11` held-out `RMSE = 1.77 °C`, leaving `+3.1 °C` error on Apr 11). | **Fixable in software.** Subtracting `6.30 hPa` from `2025-03-21 17:20 UTC` onward restores the 6-week pressure record within `< 0.8 hPa`. |
| **3. How much 1 hour on site can settle** | **Settles 100% in 1 hour.** 10 min to read logger units/model, 15 min handheld wind comparison, 25 min to update multiplier or swap to matching spare, 10 min verify. Also tells us if Mar 26–Apr 11 can be rescaled. | **Partial (diagnose, hard to fix permanently in 1 hour).** One volunteer without digging/painting tools or garden-committee permission can verify shield glare with a reference thermometer or fit a temporary baffle, but cannot relocate a buried post or repaint a community fence in 60 min. | **Settles 100% in 15 min** (re-zero with a calibration barometer kit), but low urgency because software already rescues the spring summary. |

- **Recommendation:** **Send the technician to S07 (Riverbend Farm).**
- **Why S07 beats the runner-up (S04):** Both S07 and S04 lose live data that cannot be safely fixed in software. However, **one hour at S07 completely solves the problem** (confirming the unit/pulse constant or swapping the anemometer) and may even unlock retroactive recovery of Mar 26–Apr 11 wind. At **S04**, one hour can confirm the fence glare, but physically moving the post or repainting the community fence exceeds a 1-hour quick visit—and excluding S04 daytime `temp_c` (`GHI > 0`) while keeping clean nighttime data already protects the spring summary.
- **Note on S06 (South Hills Fire Station):** Rebooted after a flat battery on Mar 24 onto local MDT (`-21,600 s = -6.0 h`), confirmed independently by GPS NMEA (`-21,599.1 s`, `n=436`) and `ghi_wm2` solar noon (`12.99 h` vs `18.99 h UTC` expected, `n=19`). Because all 7 sensors still measure cleanly, `+6 h` software shift recovers 100% of S06 and the local volunteer can flip the clock back to UTC by phone.

### Supporting numbers for S07, S02, and S06
- **S07 wind:** Abrupt drop at `2025-03-26 15:40 UTC` (`09:40 MDT`, `2.3 -> 0.3 km/h`). Pre (`n=3,694`): mean `10.82` vs lowland ref `10.15 km/h`, OLS slope `0.961`, `r=0.546`. Post (`n=2,354`): mean `2.27` vs ref `7.75 km/h`, OLS slope `0.285`, `r=0.578`. Scale factor (`old/new`): `3.37×` (OLS), `3.64×` (means), `3.89×` (medians), daily median **`3.82×`**, **IQR `[3.34, 4.28]`**.
- **S02 pressure:** Log says `"around 11 am"`; Colorado is on **MDT (`UTC - 6`)** after Mar 9 DST, so `11:20 am MDT = 17:20 UTC`. GPS on Mar 21 shows `0.0–2.0 s` offset. 10-min jump is exact between `17:10` (`836.0 hPa`, `S02-S03 = -9.9`) and `17:20` (`842.5 hPa`, `S02-S03 = -3.4`); persistent shift = **`+6.30 hPa`**.

---

## 2. S04 `temp_c` Investigation & Least Certain Flag

### Why `S04 temp_c` was changed from `keep` to daytime `exclude` (night kept)
- **What happened:** On Mar 15 the garden committee painted the fence and shield post bright white. Raising surrounding albedo bounces extra shortwave sunlight into the passive radiation shield.
- **Exact numbers:** Comparing `S04` to elevation-adjusted neighbours (`6.5 °C / 1000 m`):
  - Warming begins right after Mar 15 (`Mar 15` sunny = `+0.72 °C` -> `Mar 16` = `+2.40 °C`; unweighted changepoint splits at `2025-03-20` and walks back to `2025-03-16`).
  - **Sunny hours (`GHI > 400`):** `+0.73 °C` (pre-Mar 15) -> `+2.82 °C` (post-Mar 15) = **`+2.09 °C` shift** (reaching `+3.5` to `+6.5 °C` in April).
  - **Nighttime (`GHI == 0`):** `+0.79 °C` -> `+1.00 °C` (**`+0.21 °C`** — hours `04:00–13:00 UTC` stayed within `-0.17` to `+0.17 °C`).
- **Why we excluded daytime instead of `correct`ing with an irradiance model:** Fitting `ΔT = a + b * GHI` on `Mar 16–31` gave `R² = 0.104` (`2.05 °C per 1000 W/m²` zero-intercept). On held-out `Apr 1–11`, corrected daytime residuals still had `RMSE = 1.77 °C`, mean bias `+0.85 °C`, and **`+3.11 °C` error on Apr 11**. Thus we exclude all `GHI > 0` daytime intervals from `2025-03-16` onward (`flags.csv` notes `"night data (GHI=0) is fine"`) and warn not to use `S04` for daily highs.

### Least certain call in `flags.csv` (evidence each way)
- **Candidate: `S07 wind_kmh` (`exclude` vs `correct` by `~3.6×`)**
  - *Evidence for `exclude`:* Daily implied multiplier spans `3.34–4.28×` (IQR) with `r = 0.58`; without the spare brand's pulse constant, choosing `3.60×` (`m/s -> km/h`) vs `3.82×` risks a 10–15% systematic error.
  - *Evidence for `correct`:* Pre/post correlation with neighbours stayed steady (`0.546 -> 0.578`), showing linear tracking, and `3.64×` (mean ratio) matches `1 m/s = 3.6 km/h`.
  - *Single piece of information to settle it:* Reading the anemometer model/logger multiplier on site (or 2-minute handheld wind meter check).
- *(Alternative borderline detail: whether `S04` overcast daytime hours `0 < GHI <= 200` could also be kept — `GHI > 0` is safer because reflected diffuse glare still warms the shield and avoids keeping partial-day spikes in daily high calculations.)*

---

## 3. Where the AI Was Wrong (Real Moments From This Session)

1. **Filtering out "impossible" GPS clock offsets hid S06's 6-hour timezone jump:**
   - Early script filtered `if abs(offset) < 7200` and took one median -> reported `S06: clock offset median=1.0s`, missing `-21,599 s (-6.0 h)` after Mar 24. Caught via S06's `17:50` early end, backward row jump, and unfiltered NMEA offsets.
2. **Initially proposing `correct` (clip to 100%) for S05's `rh_pct > 100`:**
   - First `checker.py` assumed saturation was real. Cross-checking `S02` on `2025-03-10` showed `S05` reading `103–105%` at `20.8 °C` and `755 W/m²` while `S02` averaged `30.6% RH` -> changed to `exclude`.
3. **Assuming a linear GHI model could `correct` S04's daytime heating & initially marking S04 `keep`:**
   - Holding out `Apr 1–11` disproved a simple `ΔT ~ GHI` correction (`R² = 0.104`, `+3.1 °C` residual on Apr 11), leading to excluding `GHI > 0` intervals while preserving clean nighttime data.

---

## 4. Next Year (500 Unattended Stations)

- **Change:** Use **spatial k-nearest neighbours** (5–8 sites within 50 km and ±400 m elevation) instead of whole-network median; add severity tiers (`critical` outage > `warning` sensor drift > `info` real extreme); parallelize per station.
- **Drop:** Suppress routine `keep` storm/cold alerts from human queues; move slow siting drift (`daytime_radiation_bias`) to monthly siting audits.
- **Refuse to automate:** Auto-rescaling wind (`S07`) without hardware confirmation; overwriting raw CSVs; auto-editing `stations.csv` coordinates without human sign-off.

---

## 5. By Hand: S04 Solar Noon on 20 March 2025

- **From `pack/stations.csv`:** `S04` (Foothills Community Garden): `lat = 39.754° N`, `lon = -105.146°` (`105.146° W`), `elevation = 1763 m`.
- **Rough working:**
  1. Earth rotates `360° / 24 h = 15°/hour` (`4 min/degree`).
  2. `105.146° W / 15°/h = 7.0097 h ≈ 7 h 01 min` west of Greenwich (`0°`).
  3. Local Mean Noon = `12:00 + 7 h 01 min = 19:01 UTC`.
  4. On March 20 (equinox), Equation of Time is roughly `-7.5 min` -> true solar noon ≈ **`19:08 UTC`**.
- **Measured in `S04.csv` on `2025-03-20`:** Peak `ghi_wm2 = 830 W/m²` at `19:40 UTC`; median clear-day solar-day centroid across 6 weeks = `19:04 UTC` (`+3.1 min` vs `19:01 UTC`).
- **What it is useful for:** Independent, GPS-free clock & longitude sanity check (catches a `-6 h` local-time reset like S06's `13:00 UTC` noon even without GPS NMEA).
