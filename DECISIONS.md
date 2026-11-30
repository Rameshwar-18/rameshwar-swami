# Decisions — Ridgeline Schools Weather Network

## 01 — The Visit

Send the volunteer technician for one hour to **S07 (Riverbend Farm)**.

- **What to check first and what to do:** On 26 March (`15:40 UTC` / `09:40 MDT`), right after a different-brand spare anemometer was fitted, wind speed dropped abruptly from `2.3` to `0.3 km/h` while neighbours stayed near `3 km/h`. First, inspect the logger channel configuration for wind units (`m/s` vs `km/h`) and the pulse-per-revolution multiplier, plus the replacement sensor's model label (`10 min`). Second, hold a handheld anemometer beside the cups for `2–3 minutes` against the live readout and spin-check the bearings (`15 min`). Third, either update the logger multiplier—recording the exact constant so `26 Mar–11 Apr` can be evaluated for back-correction—or fit a matching-brand spare (`25 min`). Finish with `10 min` verifying live 10-minute readings against nearby S03 (`~7–8 km/h` typical).
- **Why S07 and not the runner-up (S04) or S02:**
  - **S04 (Foothills Garden)** is second-best: sunny-hour temperatures (`GHI > 0`) run `+2.1 °C` warm overall and up to `+6.5 °C` in April after the fence and post were painted white on 15 March, forcing us to exclude daytime `temp_c` while keeping clean nights (`+0.21 °C` shift). However, relocating a post or repainting a community fence needs tools and committee sign-off beyond a 1-hour visit, whereas 1 hour at S07 settles the wind fault 100%.
  - **S02 (North Mesa School)** jumped `+6.30 hPa` at `2025-03-21 17:20 UTC` (`11:20 am MDT`), but pressure tracks neighbours smoothly (`std 0.84 hPa` vs S03) and is safely fixed in software by subtracting `6.30 hPa`. *(Similarly, S06's `-6 h` MDT clock reset is fully fixed in software and via a phone call.)*

## 02 — Your Least Certain Call

My least certain decision in `flags.csv` is marking **`S07 wind_kmh`** (`2025-03-26 15:40` onward) as **`exclude`** rather than **`correct`**.

- **Evidence for `correct` (multiply by a constant):** Post-swap correlation with lowland neighbours (`S02, S03, S05, S06, S08`) stayed intact—actually rising slightly from `r = 0.546` (`n = 3,694`) to `r = 0.578` (`n = 2,354`)—showing the cups spin freely and track wind linearly. The ratio of means (`10.82/10.15` pre vs `2.27/7.75` post) gives a scale factor of **`3.64×`**, nearly identical to `1 m/s = 3.6 km/h`.
- **Evidence for `exclude`:** Across estimation methods and days, the implied factor varies substantially: `3.37×` by zero-intercept OLS, `3.64×` by means, `3.89×` by medians, and daily median **`3.82×`** with **IQR `[3.34, 4.28]`**. Guessing `3.60` vs `3.82` without knowing whether the unit is logging `m/s`, using a `4:1` pulse constant, or suffering low-wind bearing drag could inject a `10–15%` systematic bias.
- **Single piece of information that would settle it:** Reading the spare anemometer's model/pulse specification and logger unit setting on site (confirmed by a 2-minute handheld wind meter check).

## 03 — Where the AI Was Wrong

1. **Silently filtering "large" GPS clock offsets hid S06's 6-hour jump:** An early exploration script used `if abs(offset) < 7200` to discard "parse errors" and took a single per-station median, reporting `S06: clock offset median = 1.0 s`. Inspecting S06's `17:50` early end timestamp, its backward jump at row `3409`, and unfiltered NMEA offsets uncovered `436` post-reboot fixes at **`-21,599 s` (`-6.0 h`, local MDT)**.
2. **Assuming `S05 rh_pct > 100` meant real saturation (`correct` by clipping to 100%):** The first checker flagged `S05` as `correct` ("saturation is real but value > 100 is not"). Cross-checking `2025-03-10` against `S02` showed `S05` reading `103–105%` at `20.8 °C` and `755 W/m²` sunlight while `S02` averaged `30.6% RH`. Clipping to `100%` would invent saturated air on a dry sunny afternoon, so it was changed to `exclude`.
3. **Assuming an irradiance model could `correct` S04 daytime heating:** Fitting `ΔT ~ GHI` on `Mar 16–31` (`R² = 0.104`) and testing on held-out `Apr 1–11` left `RMSE = 1.77 °C` and `+3.11 °C` bias on Apr 11, proving we had to `exclude` daytime `GHI > 0` intervals instead of correcting them.

## 04 — Next Year (500 Unattended Stations)

- **What I would change:** Replace the whole-network median with **spatial k-nearest neighbours** (e.g., 5–8 stations within ~50 km and ±400 m elevation) so synoptic fronts don't look identical across distant regions. Add severity tiers (`critical` offline/outage vs `warning` drift vs `info`) and vectorize/parallelize checks per station.
- **What I would drop:** Drop individual `keep` alerts for real weather (`real_wind_storm`, `real_cold_snap`) from human review queues—500 stations would flood operators every windy week—and move slow siting drift (`daytime_radiation_bias`) into monthly site-audit summaries.
- **What I would refuse to automate:** Auto-rescaling wind speeds (`S07`) without reading hardware/units; overwriting or deleting raw CSVs; and auto-editing `stations.csv` coordinates without human sign-off (a GPS antenna swap could otherwise corrupt station history).

## 05 — By Hand: S04 Solar Noon on 20 March 2025

- From `stations.csv`, **S04** (Foothills Community Garden) is at `lat = 39.754° N`, **`lon = -105.146°`** (`105.146° W`).
- Earth rotates `360° / 24 h = 15° per hour` (`4 minutes per degree`).
- Time west of Greenwich (`0°`): `105.146° / 15°/h = 7.0097 h ≈ 7 h 01 min`.
- Adding to `12:00 UTC` gives Local Mean Noon = **`19:01 UTC`**.
- Around the 20 March equinox, the Equation of Time is roughly `-7.5 min` (the real sun trails the mean sun by ~7–8 minutes), putting true solar noon at roughly **`19:08 UTC`** (`13:08 MDT`).
- **Why it is useful here:** It gives a **GPS-free clock and longitude check**. A logger shifted to local Mountain Time (`UTC-6`, like S06 after 24 March) has its solar noon near `13:00 UTC` instead of `~19:01 UTC`, flagging a timezone error immediately from `ghi_wm2` alone.
