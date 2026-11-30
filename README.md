Name: Rameshwar Swami
Email: rameshwar.swami@mitwpu.edu.in
Video: <fill in>
Run: python checker.py <pack_folder>

# Ridgeline Schools Weather Network — Data Quality Checker

Automated data-quality checker and coordinator brief for an 8-station volunteer weather network.

## Requirements

- Python 3.10+
- Free libraries only: `pandas`, `numpy` (plus `matplotlib` if regenerating exploratory plots)

```bash
python checker.py pack
```

This writes `flags.csv` in the current working directory (`station_id, channel, start_utc, end_utc, issue, action, note`). No station IDs, dates, or maintenance-log values are hardcoded, so it works on any unseen data pack in the same schema.

## What Each Check Does

1. **Segmented GPS clock offset (`clock_offset`)**: Compares logger timestamps against valid `$GPRMC` UTC fixes in `gps/<station>.nmea`. Segments NMEA records whenever the offset jumps by > 60 s (catching mid-record reboots into local time) and handles backward timestamp jumps in the CSV. Recommends `correct` with the exact shift in seconds (and applies the shift in memory before running neighbour comparisons).
2. **Duplicate timestamps (`duplicate_timestamp`)**: Detects duplicated `timestamp_utc` rows not already explained by a clock-reset overlap, grouping contiguous blocks into one row per incident (`exclude`).
3. **GPS position vs `stations.csv` (`gps_position_mismatch`)**: Computes median `$GPGGA` coordinates and compares against `stations.csv` using Haversine distance. Flags discrepancies > 500 m (`correct` on `metadata`).
4. **Solar noon vs longitude (`solar_noon_offset`)**: Groups clear-day `ghi_wm2` (`max > 300 W/m²`) by local solar day (`utc + lon/15 h`) so evening tails never wrap across UTC midnight, computes the energy-weighted solar-day centroid, and compares against expected solar noon (`12 - lon/15 h`). Flags offsets > 1.0 h (`correct`).
5. **Gaps & truncation (`gap`)**: Flags internal intervals > `1.5 × logger_interval_min` and > 6 h missing coverage at the start or end relative to the network (`exclude`).
6. **Physical range & isolated spikes (`physical_range`, `spike`)**: Flags readings outside conservative physical bounds (`temp_c` `[-45, 50]`, `pressure_hpa` `[550, 1050]`, `wind_kmh` `[0, 250]`, `wind_dir_deg` `[0, 360]`, `rain_mm` `[0, 150]`, `ghi_wm2` `[0, 1400]`) and 1–2 step isolated outliers (> 3-h rolling median ± max(`8 × MAD`, channel delta)) not corroborated by neighbours (`exclude`).
7. **Flatlines & humidity saturation (`flatline`, `rh_stuck_saturated`, `rh_above_100`, `rh_prolonged_100`)**: Flags continuous channels stuck at an identical value for ≥ 3 h (`exclude`). For `rh_pct >= 100`, bridges brief 10–30 min dips and compares against neighbour median RH: sustained > 100% or ≥ 6 h at 100% while neighbours are < 80% RH is flagged as a condensation/wet sensor fault (`exclude`), whereas prolonged 100% corroborated by humid neighbours is kept (`keep`).
8. **Pressure step changes (`step_change`)**: Detects abrupt single-step jumps > 3.0 hPa relative to the median neighbour 10-min pressure tendency, confirmed by ≥ 3 days persistence using only neighbours present in both pre- and post-windows (`correct`).
9. **Blocked rain gauge & dry-weather backlog dump (`rain_gauge_blocked`, `rain_dump_artifact`)**: Flags days with `0.0 mm` while ≥ 70% of reporting neighbours record ≥ 2.0 mm (network median ≥ 5.0 mm/day), extending across adjacent zero-mm wet days (`exclude`). Also flags sudden single-interval bursts ≥ 5.0 mm during dry weather (`rh_pct < 60%`) while neighbours see < 1.0 mm (`exclude`).
10. **Wind distribution shift (`wind_sensor_shift`)**: Fits a two-piece least-squares changepoint on daily `log(station_wind / network_median_wind)` (for windy days ≥ 3 km/h) and flags persistent scaling shifts ≥ 2.2× sustained ≥ 3 days on each side (`exclude`).
11. **Elevation-adjusted temperature comparison (`neighbour_temp_offset`, `daytime_radiation_bias`)**: Adjusts neighbours to station elevation using a `6.5 °C / 1000 m` lapse rate. Flags sustained ≥ 7-day whole-day offsets > 4.0 °C, and detects daytime-only radiative heating shifts (> 1.5 °C jump in sunny-hour `GHI > 400` residual while nighttime stays within < 0.8 °C) as `keep` for coordinator review.
12. **Real extreme weather verification (`real_wind_storm`, `real_cold_snap`)**: Verifies gale gusts (`>= 50 km/h`) and high-altitude cold (`<= -15 °C`) against regional storm winds and lapse-rate expectations, marking them `keep`.

## Assumptions Made

- All stations in a pack belong to the same regional weather regime (within ~150 km) so median neighbour checks are physically meaningful.
- Station timestamps are intended to be UTC (`timestamp_utc`).
- A standard atmospheric temperature lapse rate of `6.5 °C / 1000 m` approximates elevation differences between stations.
- `maintenance_log.md` is free-form text and is **not** parsed or trusted by `checker.py`; all detections come strictly from sensor data and NMEA logs.

## What Is Not Done

- **No in-place modification of raw data**: `checker.py` only writes `flags.csv`; it does not emit cleaned station CSVs.
- **Wind direction (`wind_dir_deg`) cross-checks**: Only physical bounds (`[0, 360]`) are checked; wind-vane orientation offsets (e.g., 180° misalignment) against neighbours are not implemented.
- **Automatic wind rescaling**: Post-swap wind shifts (such as `S07` after March 26) are marked `exclude` rather than auto-multiplied until the sensor calibration constant is verified on site.
- **Unattended 500-station scaling**: Neighbour comparisons use all other stations in the pack rather than spatial k-nearest-neighbours, which would be needed for a much wider geographic network.
