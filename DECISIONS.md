# Decisions — Ridgeline Schools Weather Network

## 01 — The Visit

Send the volunteer technician for one hour to **S07 (Riverbend Farm)**.

- **What to check first and what to do:** On 26 March (`15:40 UTC` / `09:40 MDT`), immediately after fitting a different-brand spare anemometer, wind speed dropped from `2.3` to `0.3 km/h` while neighbours stayed near `3 km/h`. First, check the logger wind units (`m/s` vs `km/h`) and pulse multiplier plus the spare sensor's model label (`10 min`). Next, hold a handheld wind meter beside the cups for `2–3 min` against the live readout and check bearings (`15 min`). Then update the multiplier—recording the exact number so `26 Mar–11 Apr` can be assessed for recovery—or fit a matching-brand spare (`25 min`), and verify live 10-minute readings against S03 (`10 min`).
- **Why S07 over runner-up S04 and S02:** At **S04 (Foothills Garden)**, sunny `temp_c` (`GHI > 0`) runs `+2.1 °C` warm overall and up to `+6.5 °C` in April after the fence and post were painted white on 15 March; however, moving a post or repainting a community fence exceeds one hour without tools or committee sign-off, whereas 1 hour at S07 solves the wind fault completely. **S02** (`+6.30 hPa` at `2025-03-21 17:20 UTC` / `11:20 am MDT`) tracks neighbours smoothly (`std 0.84 hPa` vs S03) and is safely corrected in software (`-6.30 hPa`), just as S06's `-6 h` clock reset is.

## 02 — Your Least Certain Call

My least certain call in `flags.csv` is marking **`S07 wind_kmh`** (`2025-03-26 15:40` onward) **`exclude`** instead of **`correct`**.

- **Evidence for `correct`:** Correlation with lowland neighbours (`S02, S03, S05, S06, S08`) held steady (`r = 0.546` before vs `r = 0.578` after), proving the cups spin linearly, and the ratio of means gives **`3.64×`**—matching `1 m/s = 3.6 km/h`.
- **Evidence for `exclude`:** The implied multiplier varies across methods and days (`3.37×` OLS, `3.64×` means, `3.89×` medians; daily median **`3.82×`**, **IQR `[3.34, 4.28]`**). Guessing `3.60` vs `3.82` without knowing the pulse constant or bearing drag risks a `10–15%` systematic bias.
- **What settles it:** Reading the replacement anemometer's model/pulse constant and logger unit setting on site (with a 2-minute handheld wind meter check).

## 03 — Where the AI Was Wrong

1. **Filtering out large GPS offsets hid S06's 6-hour jump:** An early script filtered `if abs(offset) < 7200` as "parse errors" and took one median per station, reporting `S06: median = 1.0 s`. Checking S06's `17:50` end time, row `3409` backward jump, and unfiltered NMEA offsets uncovered `436` fixes at **`-21,599 s` (`-6.0 h`, MDT)**.
2. **Proposing `correct` (clip to 100%) for `S05 rh_pct > 100`:** Initial code assumed saturation was real. Comparing `2025-03-10` against `S02` showed `S05` reading `103–105%` at `20.8 °C` and `755 W/m²` while `S02` averaged `30.6% RH`—forcing `exclude` instead.
3. **Assuming a linear GHI model could fix S04 daytime heating:** Fitting `ΔT ~ GHI` on `Mar 16–31` (`R² = 0.104`) and validating on held-out `Apr 1–11` left `RMSE = 1.77 °C` and `+3.11 °C` error on Apr 11, proving daytime `GHI > 0` had to be excluded.

## 04 — Next Year (500 Unattended Stations)

- **Change:** Use **spatial k-nearest neighbours** (5–8 sites within ~50 km and ±400 m elevation) instead of whole-network median; add severity tiers (`critical` outages > `warning` drift > `info`) and parallelize per station.
- **Drop:** Suppress routine `keep` storm/cold alerts (`real_wind_storm`, `real_cold_snap`) from human review queues, and move slow siting drift (`daytime_radiation_bias`) to monthly audits.
- **Refuse to automate:** Auto-rescaling wind (`S07`) without reading hardware/units; overwriting raw CSVs; auto-editing `stations.csv` coordinates without human sign-off.

## 05 — By Hand: S04 Solar Noon on 20 March 2025

- **S04** (`stations.csv`): `lat = 39.754° N`, **`lon = -105.146°`** (`105.146° W`).
- Earth rotates `360° / 24 h = 15°/hour` (`4 min/degree`).
- West of Greenwich (`0°`): `105.146° / 15°/h = 7.0097 h ≈ 7 h 01 min`.
- Local Mean Noon: `12:00 + 7 h 01 min =` **`19:01 UTC`**; including the 20 March Equation of Time (`≈ -7.5 min`, apparent sun trails mean sun) gives true solar noon ≈ **`19:08 UTC`** (`13:08 MDT`).
- **Why it is useful:** A GPS-free clock and longitude sanity check—any logger reset to local Mountain Time (`UTC-6`, like S06) shifts solar noon to `~13:00 UTC` and stands out immediately in `ghi_wm2`.
