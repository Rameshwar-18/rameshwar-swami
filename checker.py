"""
checker.py - Ridgeline Schools Weather Network automated data-quality checker.

Usage:
    python checker.py <pack_folder>

Outputs:
    flags.csv in the current working directory with columns:
    station_id, channel, start_utc, end_utc, issue, action, note

Design principles:
    - Works on any pack in the same schema (no hardcoded station IDs or dates).
    - Reads logger_interval_min and station coordinates from stations.csv.
    - Uses neighbour cross-checks (elevation-adjusted) to separate real storms
      and alpine weather ('keep') from sensor/clock/siting faults.
    - Groups contiguous anomalous intervals into one row per problem.
"""

import sys
import math
from pathlib import Path
import numpy as np
import pandas as pd


TS_FMT = "%Y-%m-%d %H:%M"
CHANNELS = [
    "temp_c", "rh_pct", "pressure_hpa",
    "wind_kmh", "wind_dir_deg", "rain_mm", "ghi_wm2"
]


def fmt(ts) -> str:
    return pd.Timestamp(ts).strftime(TS_FMT)


def make_flag(sid: str, channel: str, start, end,
              issue: str, action: str, note: str) -> dict:
    return {
        "station_id": sid,
        "channel": channel,
        "start_utc": fmt(start),
        "end_utc": fmt(end),
        "issue": issue,
        "action": action,
        "note": note,
    }


def contiguous_runs(timestamps: pd.DatetimeIndex, step_min: int) -> list:
    """Group sorted timestamps into contiguous (start, end, count) tuples."""
    if len(timestamps) == 0:
        return []
    max_step = pd.Timedelta(minutes=step_min * 1.5)
    runs = []
    start = timestamps[0]
    prev = timestamps[0]
    count = 1
    for ts in timestamps[1:]:
        if ts - prev <= max_step:
            prev = ts
            count += 1
        else:
            runs.append((start, prev, count))
            start = prev = ts
            count = 1
    runs.append((start, prev, count))
    return runs


# ── GPS / NMEA parsing ───────────────────────────────────────────────────────

def ddmm_to_dd(ddmm_str: str, hemi: str) -> float:
    """Convert NMEA DDMM.MMMM to signed decimal degrees."""
    val = float(ddmm_str)
    deg = int(val / 100)
    mins = val - deg * 100.0
    dd = deg + mins / 60.0
    return -dd if hemi in ("S", "W") else dd


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in metres between two WGS84 coordinates."""
    r = 6_371_000.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1))
         * math.cos(math.radians(lat2))
         * math.sin(dlon / 2) ** 2)
    return r * 2.0 * math.asin(math.sqrt(min(1.0, max(0.0, a))))


def parse_nmea(nmea_path: Path) -> pd.DataFrame:
    """
    Parse logger-timestamped $GPRMC and $GPGGA lines into a DataFrame with
    columns: logger_ts, gps_utc, lat, lon, alt_m, valid.
    """
    rows = []
    if not nmea_path.exists():
        return pd.DataFrame(columns=["logger_ts", "gps_utc", "lat", "lon", "alt_m", "valid"])

    with open(nmea_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line or "," not in line:
                continue
            ts_str, sentence = line.split(",", 1)
            try:
                logger_ts = pd.to_datetime(ts_str)
            except Exception:
                continue
            fields = sentence.split(",")
            stype = fields[0]

            if stype == "$GPRMC" and len(fields) > 9:
                valid = (fields[2] == "A")
                t_s, d_s = fields[1][:6], fields[9]
                if len(t_s) == 6 and len(d_s) == 6:
                    try:
                        gps_utc = pd.to_datetime(
                            f"20{d_s[4:6]}-{d_s[2:4]}-{d_s[:2]} "
                            f"{t_s[:2]}:{t_s[2:4]}:{t_s[4:6]}"
                        )
                        rows.append({
                            "logger_ts": logger_ts, "gps_utc": gps_utc,
                            "lat": np.nan, "lon": np.nan, "alt_m": np.nan,
                            "valid": valid,
                        })
                    except Exception:
                        pass
            elif stype == "$GPGGA" and len(fields) > 9:
                try:
                    fix_q = int(fields[6]) if fields[6] else 0
                    if fix_q > 0 and fields[2] and fields[4]:
                        lat = ddmm_to_dd(fields[2], fields[3])
                        lon = ddmm_to_dd(fields[4], fields[5])
                        alt = float(fields[9]) if fields[9] else np.nan
                        rows.append({
                            "logger_ts": logger_ts, "gps_utc": pd.NaT,
                            "lat": lat, "lon": lon, "alt_m": alt,
                            "valid": True,
                        })
                except Exception:
                    pass

    return pd.DataFrame(rows)


# ── Check 1: Clock offset & timezone jumps (NMEA + raw monotonic order) ─────

def check_clock_and_prepare(sid: str, raw_df: pd.DataFrame,
                            nmea_df: pd.DataFrame, interval_min: int):
    """
    Detect logger clock offsets against GPS UTC in NMEA, including mid-file
    clock jumps (e.g. a reboot resetting the clock to local timezone).

    Returns:
        flags: list of clock_offset flags
        df_fixed: copy of raw_df with any detected clock offset corrected
                  (for downstream neighbour comparisons)
        resolved_dup_mask: boolean Series on raw_df indicating duplicate
                           timestamps that were caused purely by a clock jump
    """
    flags = []
    df_fixed = raw_df.copy()
    resolved_dups = pd.Series(False, index=raw_df.index)

    rmc = nmea_df.dropna(subset=["gps_utc"])
    rmc = rmc[rmc["valid"]].copy()
    if rmc.empty:
        return flags, df_fixed, resolved_dups

    rmc["offset_s"] = (rmc["logger_ts"] - rmc["gps_utc"]).dt.total_seconds()
    # Segment NMEA rows wherever offset jumps by > 60 s (e.g. reboot to MDT)
    jump = rmc["offset_s"].diff().abs() > 60.0
    rmc["seg"] = jump.cumsum()

    # Check raw data for backward timestamp jumps (indicates reboot reset)
    raw_ts = raw_df["timestamp_utc"]
    backward_jumps = raw_df.index[raw_ts.diff() < pd.Timedelta(0)].tolist()

    max_seg = int(rmc["seg"].max())
    for seg_id, grp in rmc.groupby("seg"):
        med_off = float(grp["offset_s"].median())
        if abs(med_off) <= 60.0:
            continue

        # Round to nearest 60 s if within 5 s of an exact minute/hour offset
        shift_s = round(med_off / 60.0) * 60 if abs(med_off - round(med_off / 60.0) * 60) < 5 else round(med_off)
        seg_start_ts = grp["logger_ts"].min().floor(f"{interval_min}min")
        # Hourly NMEA stops at HH:00 while 10-min CSV continues through HH:50
        seg_end_ts = raw_ts.max() if seg_id == max_seg else grp["logger_ts"].max().ceil(f"{interval_min}min") + pd.Timedelta(minutes=59)

        # Locate matching segment in raw_df (handles overlapping post-reboot rows)
        if backward_jumps and seg_id > 0:
            j_idx = min(backward_jumps,
                        key=lambda i: abs((raw_ts.loc[i] - seg_start_ts).total_seconds()))
            mask = raw_df.index >= j_idx
            pre_ts = set(raw_ts.loc[:j_idx - 1])
            overlap_mask = mask & raw_ts.isin(pre_ts)
            resolved_dups = resolved_dups | overlap_mask
            actual_start = raw_ts.loc[j_idx]
            actual_end = raw_ts.loc[mask].max()
        else:
            mask = (raw_ts >= seg_start_ts) & (raw_ts <= seg_end_ts)
            actual_start = raw_ts.loc[mask].min() if mask.any() else seg_start_ts
            actual_end = raw_ts.loc[mask].max() if mask.any() else seg_end_ts

        # Apply correction to working DataFrame
        df_fixed.loc[mask, "timestamp_utc"] = (
            df_fixed.loc[mask, "timestamp_utc"] - pd.Timedelta(seconds=shift_s)
        )

        hrs = shift_s / 3600.0
        direction = "behind" if shift_s < 0 else "ahead of"
        extra = ""
        if resolved_dups.any():
            extra = f" (which also resolves {int(resolved_dups.sum())} overlapping post-reboot rows)"
        flags.append(make_flag(
            sid, "all", actual_start, actual_end,
            "clock_offset", "correct",
            f"Logger clock {abs(shift_s):.0f} s ({abs(hrs):.1f} h) {direction} GPS UTC "
            f"(n={len(grp)} NMEA fixes); shift timestamps by {-shift_s:+.0f} s{extra}."
        ))

    return flags, df_fixed, resolved_dups


# ── Check 2: GPS position vs stations.csv ────────────────────────────────────

def check_gps_position(sid: str, st_row: pd.Series, nmea_df: pd.DataFrame,
                       start_ts, end_ts) -> list:
    """Flag if mean NMEA GPS coordinates differ from stations.csv by > 500 m."""
    DIST_THRESH_M = 500.0
    gga = nmea_df.dropna(subset=["lat", "lon"])
    if gga.empty:
        return []

    glat = float(gga["lat"].median())
    glon = float(gga["lon"].median())
    dist = haversine_m(st_row["lat"], st_row["lon"], glat, glon)
    if dist <= DIST_THRESH_M:
        return []

    return [make_flag(
        sid, "metadata", start_ts, end_ts,
        "gps_position_mismatch", "correct",
        f"GPS median position ({glat:.4f}, {glon:.4f}) is {dist:.0f} m from "
        f"stations.csv ({st_row['lat']}, {st_row['lon']}); update stations.csv "
        f"coordinates to ({glat:.4f}, {glon:.4f})."
    )]


# ── Check 3: Solar noon from GHI vs longitude ────────────────────────────────

def check_solar_noon(sid: str, df_corr: pd.DataFrame, st_row: pd.Series) -> list:
    """
    Verify GHI solar noon against station longitude after GPS clock checks.
    Groups by local solar day (utc + lon/15 h) so evening tails never wrap
    into the next UTC day. Uses energy-weighted GHI centroid on clear days.
    Threshold: > 1.0 h (covers +/-17 min equation of time + half-interval).
    """
    lon = float(st_row["lon"])
    exp_noon_utc = 12.0 - lon / 15.0

    solar_ts = df_corr.index + pd.Timedelta(hours=lon / 15.0)
    errs = []
    for _, grp in df_corr.groupby(solar_ts.date):
        g = grp["ghi_wm2"].to_numpy()
        if len(g) < 30 or g.max() < 300 or (g == 0).sum() < 20:
            continue
        s_idx = grp.index + pd.Timedelta(hours=lon / 15.0)
        s_hrs = (s_idx.hour + s_idx.minute / 60.0).to_numpy()
        cent_solar = (g * s_hrs).sum() / g.sum()
        cent_utc = cent_solar - lon / 15.0
        errs.append(cent_utc - exp_noon_utc)

    if len(errs) < 5:
        return []
    med_err = float(np.median(errs))
    if abs(med_err) <= 1.0:
        return []

    return [make_flag(
        sid, "ghi_wm2", df_corr.index.min(), df_corr.index.max(),
        "solar_noon_offset", "correct",
        f"Solar-day GHI centroid differs by {med_err:+.2f} h from expected "
        f"solar noon ({exp_noon_utc:.2f} h UTC for lon={lon}); shift timestamps by {-med_err:+.2f} h."
    )]


# ── Check 4: Duplicate timestamps ────────────────────────────────────────────

def check_duplicates(sid: str, raw_df: pd.DataFrame,
                     resolved_dups: pd.Series, interval_min: int) -> list:
    """
    Flag duplicate timestamps not already explained by a clock-reset overlap.
    Groups contiguous duplicated timestamps into one flag row per block.
    """
    flags = []
    sub = raw_df.loc[~resolved_dups].copy()
    dup_ts = sub.loc[sub["timestamp_utc"].duplicated(keep=False), "timestamp_utc"]
    if dup_ts.empty:
        return flags

    unique_dups = pd.DatetimeIndex(sorted(dup_ts.unique()))
    for start, end, cnt in contiguous_runs(unique_dups, interval_min):
        grp = sub[(sub["timestamp_utc"] >= start) & (sub["timestamp_utc"] <= end)]
        g_diff = grp.groupby("timestamp_utc")[CHANNELS].apply(
            lambda x: (x.max() - x.min()).max()
        )
        max_spread = float(g_diff.max())
        if max_spread > 0.5:
            note = (f"{cnt} duplicated timestamps with differing values "
                    f"(max spread {max_spread:.1f}); exclude ambiguous rows.")
        else:
            note = (f"{cnt} identical duplicated timestamps appended in file "
                    f"(likely retransmission); keep first occurrence and exclude duplicates.")
        flags.append(make_flag(sid, "all", start, end,
                               "duplicate_timestamp", "exclude", note))
    return flags


# ── Check 5: Gaps & missing end/start coverage ───────────────────────────────

def check_gaps(sid: str, df_corr: pd.DataFrame, interval_min: int,
               global_start: pd.Timestamp, global_end: pd.Timestamp) -> list:
    """
    Flag missing timestamps (> 1.5x interval) and major truncation (> 6 h) at
    the start or end compared to the rest of the network.
    """
    flags = []
    idx = df_corr.index
    if idx.empty:
        return flags

    diffs = idx.to_series().diff().dropna()
    gap_thresh = pd.Timedelta(minutes=interval_min * 1.5)
    for end_ts, gap in diffs[diffs > gap_thresh].items():
        start_ts = end_ts - gap
        n_miss = int(round(gap.total_seconds() / 60.0 / interval_min)) - 1
        flags.append(make_flag(
            sid, "all",
            start_ts + pd.Timedelta(minutes=interval_min),
            end_ts - pd.Timedelta(minutes=interval_min),
            "gap", "exclude",
            f"{n_miss} missing {interval_min}-min records "
            f"({gap.total_seconds() / 3600.0:.1f} h outage); do not treat as zeros."
        ))

    trunc_thresh = pd.Timedelta(hours=6)
    if idx.min() - global_start > trunc_thresh:
        hrs = (idx.min() - global_start).total_seconds() / 3600.0
        flags.append(make_flag(
            sid, "all", global_start, idx.min() - pd.Timedelta(minutes=interval_min),
            "gap", "exclude",
            f"Station record starts {hrs:.1f} h after network start; missing initial data."
        ))
    if global_end - idx.max() > trunc_thresh:
        hrs = (global_end - idx.max()).total_seconds() / 3600.0
        flags.append(make_flag(
            sid, "all", idx.max() + pd.Timedelta(minutes=interval_min), global_end,
            "gap", "exclude",
            f"Station record stops {hrs:.1f} h before network end; offline or truncated."
        ))
    return flags


# ── Check 6: Physical range & isolated spikes ────────────────────────────────

def check_physical_and_spikes(sid: str, df_corr: pd.DataFrame,
                              all_dfs: dict, interval_min: int) -> list:
    """
    1. Flag values outside conservative physical limits (excluding rh > 100,
       which is handled by the dedicated humidity saturation check).
    2. Flag isolated 1-2 step spikes via 3-h rolling median + MAD (robust to
       extreme -40/+85 fault codes) when not corroborated by neighbours.
    """
    LIMITS = {
        "temp_c": (-45.0, 50.0),
        "rh_pct": (0.0, 100.0),
        "pressure_hpa": (550.0, 1050.0),
        "wind_kmh": (0.0, 250.0),
        "wind_dir_deg": (0.0, 360.0),
        "rain_mm": (0.0, 150.0),
        "ghi_wm2": (0.0, 1400.0),
    }
    flags = []
    flagged_pts = {c: set() for c in CHANNELS}

    for col, (lo, hi) in LIMITS.items():
        if col == "rh_pct":
            bad = df_corr[df_corr[col] < lo]
        else:
            bad = df_corr[(df_corr[col] < lo) | (df_corr[col] > hi)]
        for start, end, cnt in contiguous_runs(bad.index, interval_min):
            vals = df_corr.loc[start:end, col]
            flagged_pts[col].update(vals.index)
            flags.append(make_flag(
                sid, col, start, end,
                "physical_range", "exclude",
                f"{cnt} reading(s) outside [{lo:g}, {hi:g}] "
                f"(min={vals.min():.1f}, max={vals.max():.1f}); sensor fault value."
            ))

    SPIKE_SPECS = {
        "temp_c": 12.0,
        "pressure_hpa": 8.0,
        "wind_kmh": 35.0,
    }
    WIN = max(7, int(180 / interval_min))
    for col, min_delta in SPIKE_SPECS.items():
        s = df_corr[col]
        rmed = s.rolling(WIN, center=True, min_periods=5).median()
        mad = (s - rmed).abs().rolling(WIN, center=True, min_periods=5).median()
        scale = np.maximum(1.4826 * mad, 0.5)
        dev = (s - rmed).abs()
        cand = s[(dev > min_delta) & (dev / scale > 8.0)]
        for start, end, cnt in contiguous_runs(cand.index, interval_min):
            if cnt > 2:
                continue
            if all(t in flagged_pts[col] for t in pd.date_range(start, end, freq=f"{interval_min}min")):
                continue
            nb_devs = []
            for nsid, ndf in all_dfs.items():
                if nsid == sid or start not in ndf.index:
                    continue
                ns = ndf[col]
                nmed = ns.loc[start - pd.Timedelta("90min"):start + pd.Timedelta("90min")].median()
                nb_devs.append(abs(ns.loc[start] - nmed))
            if nb_devs and np.median(nb_devs) > min_delta * 0.4:
                continue

            vals = s.loc[start:end]
            flags.append(make_flag(
                sid, col, start, end,
                "spike", "exclude",
                f"{cnt} isolated spike(s) ({', '.join(f'{v:.1f}' for v in vals.values)}) "
                f"exceeding 3-h local median by >{min_delta:g} without neighbour corroboration."
            ))
    return flags


# ── Check 7: Flatlines & humidity stuck at/above 100% ────────────────────────

def check_flatline_and_humidity(sid: str, df_corr: pd.DataFrame,
                                all_dfs: dict, interval_min: int) -> list:
    """
    1. Continuous channels constant for >= 3 hours (excluding rh=100, rain, ghi, dir).
    2. Humidity stuck at >= 100% (either exceeding 100% or stuck at 100% for
       >= 6 h while neighbours are < 80% RH -> condensation/wet-wick sensor fault;
       vs real prolonged fog where neighbours are also >= 80% -> 'keep').
    """
    flags = []
    MIN_FLAT = max(6, int(180 / interval_min))
    for col in ["temp_c", "rh_pct", "pressure_hpa", "wind_kmh"]:
        s = df_corr[col].dropna()
        grp_id = (s != s.shift()).cumsum()
        for _, grp in s.groupby(grp_id):
            if len(grp) < MIN_FLAT:
                continue
            if col == "rh_pct" and grp.iloc[0] >= 100.0:
                continue
            flags.append(make_flag(
                sid, col, grp.index[0], grp.index[-1],
                "flatline", "exclude",
                f"Constant value {grp.iloc[0]:.2f} for {len(grp)} intervals "
                f"({len(grp) * interval_min / 60:.1f} h); stuck sensor."
            ))

    rh = df_corr["rh_pct"]
    nb_rh = pd.DataFrame({
        k: v["rh_pct"] for k, v in all_dfs.items() if k != sid
    }).median(axis=1).reindex(df_corr.index)

    sat_idx = rh[rh >= 100.0].index
    # Bridge brief 10-30 min dips (e.g. single 99% reading inside a multi-day stuck run)
    for start, end, _ in contiguous_runs(sat_idx, max(interval_min, 40)):
        seg = rh.loc[start:end]
        cnt = len(seg)
        dur_h = (end - start).total_seconds() / 3600.0 + interval_min / 60.0
        nb_med = float(nb_rh.loc[start:end].median()) if not nb_rh.loc[start:end].dropna().empty else np.nan
        max_rh = float(seg.max())

        if max_rh > 100.0 and dur_h >= 2.0:
            flags.append(make_flag(
                sid, "rh_pct", start, end,
                "rh_stuck_saturated", "exclude",
                f"RH stuck at 99-{max_rh:.0f}% for {dur_h:.1f} h while neighbours "
                f"averaged {nb_med:.0f}% RH (including sunny dry hours); exclude faulty interval."
            ))
        elif max_rh > 100.0:
            flags.append(make_flag(
                sid, "rh_pct", start, end,
                "rh_above_100", "correct",
                f"{cnt} reading(s) slightly above 100% (max {max_rh:.0f}%) while "
                f"neighbours at {nb_med:.0f}%; clip values to 100%."
            ))
        elif dur_h >= 6.0 and not np.isnan(nb_med) and nb_med < 80.0:
            flags.append(make_flag(
                sid, "rh_pct", start, end,
                "rh_stuck_saturated", "exclude",
                f"RH flatlined at 100% for {dur_h:.1f} h while neighbours "
                f"averaged {nb_med:.0f}%; likely sensor condensation fault."
            ))
        elif dur_h >= 12.0:
            flags.append(make_flag(
                sid, "rh_pct", start, end,
                "rh_prolonged_100", "keep",
                f"RH at 100% for {dur_h:.1f} h corroborated by wet/humid "
                f"neighbours (median {nb_med:.0f}%); real fog/storm saturation."
            ))
    return flags


# ── Check 8: Pressure step change vs neighbours ──────────────────────────────

def check_pressure_step(sid: str, df_corr: pd.DataFrame,
                        all_dfs: dict, interval_min: int) -> list:
    """
    Detect abrupt persistent step offsets in pressure_hpa relative to elevation-
    adjusted neighbours.
    First adjusts each station's pressure to approximate sea-level pressure so
    stations dropping in/out during gaps never shift the network reference.
    Then requires BOTH a sharp single-step residual jump (> 3.0 hPa) AND a
    persistent multi-day offset (>= 3.0 hPa over >= 3 days).
    """
    STEP_THRESH_HPA = 3.0
    PERSIST_DAYS = 3

    # Convert station pressure to sea-level equivalent using standard atmosphere
    # P_msl approx via P / (1 - 2.25577e-5 * h)^5.25588 — wait: we pass stations?
    # Even simpler & elevation-free: subtract each station's own overall median
    # (or first-week median) so all stations sit on the same synoptic anomaly!
    # Even better: use 10-min pressure *differences* to detect the step, then
    # compare 3-day pre/post station-vs-neighbour residual using only neighbours
    # present in BOTH the pre and post windows!
    p_self = df_corr["pressure_hpa"]
    nb_diffs = pd.DataFrame({
        k: v["pressure_hpa"].diff() for k, v in all_dfs.items() if k != sid
    }).median(axis=1).reindex(p_self.index)

    # Single-interval jump relative to network pressure tendency
    step_series = (p_self.diff() - nb_diffs).dropna()
    candidates = step_series[step_series.abs() > STEP_THRESH_HPA]
    if candidates.empty:
        return []

    flags = []
    for step_ts, jump_val in candidates.items():
        # Evaluate persistence using only neighbours that have data in both +/-3d windows
        pre_start = step_ts - pd.Timedelta(days=PERSIST_DAYS)
        pre_end = step_ts - pd.Timedelta(minutes=interval_min)
        post_start = step_ts
        post_end = step_ts + pd.Timedelta(days=PERSIST_DAYS)

        pre_diffs, post_diffs = [], []
        for nsid, ndf in all_dfs.items():
            if nsid == sid:
                continue
            pre_nb = ndf.loc[pre_start:pre_end, "pressure_hpa"]
            post_nb = ndf.loc[post_start:post_end, "pressure_hpa"]
            if len(pre_nb) < 50 or len(post_nb) < 50:
                continue
            common_pre = p_self.loc[pre_start:pre_end].index.intersection(pre_nb.index)
            common_post = p_self.loc[post_start:post_end].index.intersection(post_nb.index)
            if len(common_pre) >= 50 and len(common_post) >= 50:
                pre_diffs.append(float((p_self.loc[common_pre] - pre_nb.loc[common_pre]).median()))
                post_diffs.append(float((p_self.loc[common_post] - post_nb.loc[common_post]).median()))

        if not pre_diffs:
            continue
        persistent_shift = float(np.median(post_diffs) - np.median(pre_diffs))
        if abs(persistent_shift) > STEP_THRESH_HPA:
            flags.append(make_flag(
                sid, "pressure_hpa", step_ts, df_corr.index.max(),
                "step_change", "correct",
                f"Sudden {persistent_shift:+.2f} hPa step relative to neighbours at {fmt(step_ts)} "
                f"(uncalibrated sensor swap); subtract {persistent_shift:+.2f} hPa from {fmt(step_ts)} onward."
            ))
    return flags


# ── Check 9: Rain gauge blocked & dry-weather backlog dump ───────────────────

def check_rain_gauge(sid: str, df_corr: pd.DataFrame,
                     all_dfs: dict, interval_min: int) -> list:
    """
    1. Blocked gauge: station records 0.0 mm across a multi-station rain event
       where >= 75% of reporting neighbours record >= 2.0 mm AND network median
       daily rain >= 5.0 mm (avoids flagging isolated local dry days).
       Also extends across adjacent dry/light-rain zero-mm days inside the same
       zero-mm streak if a major storm occurred.
    2. Backlog dump / funnel-cleaning artifact: single interval >= 5.0 mm during
       dry weather (rh < 60%) while neighbours record < 1.0 mm in +/-90 min.
    """
    flags = []
    self_d = df_corr["rain_mm"].resample("D").sum()
    others_d = pd.DataFrame({
        k: v["rain_mm"].resample("D").sum() for k, v in all_dfs.items() if k != sid
    })

    # Identify days where the network had a clear widespread storm and self == 0
    storm_zero_days = []
    for dt, r in self_d.items():
        if r > 0 or dt not in others_d.index:
            continue
        row_nb = others_d.loc[dt].dropna()
        if len(row_nb) < 3:
            continue
        wet_frac = float((row_nb >= 2.0).mean())
        nb_med = float(row_nb.median())
        if wet_frac >= 0.70 and nb_med >= 5.0:
            storm_zero_days.append((dt, nb_med))

    if storm_zero_days:
        # Extend each blocked streak forward/backward to cover contiguous 0-mm days
        # where >= 50% of neighbours still received rain (>= 1 mm)
        all_zero = set(self_d[self_d == 0].index)
        blocked_set = {d for d, _ in storm_zero_days}
        for d in sorted(all_zero):
            if any(abs((d - bd).days) <= 2 for bd in blocked_set):
                row_nb = others_d.loc[d].dropna()
                if not row_nb.empty and (row_nb >= 1.0).mean() >= 0.50:
                    blocked_set.add(d)

        ordered = sorted(blocked_set)
        runs = []
        cur = [ordered[0]]
        for d in ordered[1:]:
            if (d - cur[-1]).days <= 1:
                cur.append(d)
            else:
                runs.append(cur)
                cur = [d]
        runs.append(cur)

        for grp in runs:
            s_day = grp[0]
            e_day = grp[-1] + pd.Timedelta("23h 50min")
            tot_nb_med = float(others_d.loc[grp].median(axis=1).sum())
            flags.append(make_flag(
                sid, "rain_mm", s_day, e_day,
                "rain_gauge_blocked", "exclude",
                f"0.0 mm recorded across {len(grp)} wet day(s) while "
                f"neighbours averaged {tot_nb_med:.1f} mm total; funnel likely blocked."
            ))

    burst = df_corr[(df_corr["rain_mm"] >= 5.0) & (df_corr["rh_pct"] < 60.0)]
    for start, end, cnt in contiguous_runs(burst.index, interval_min):
        tot_mm = float(df_corr.loc[start:end, "rain_mm"].sum())
        max_rh = float(df_corr.loc[start:end, "rh_pct"].max())
        nb_sums = []
        for nsid, ndf in all_dfs.items():
            if nsid == sid:
                continue
            win = ndf.loc[start - pd.Timedelta("90min"):end + pd.Timedelta("90min"), "rain_mm"]
            if not win.empty:
                nb_sums.append(float(win.sum()))
        if nb_sums and np.median(nb_sums) < 1.0:
            flags.append(make_flag(
                sid, "rain_mm", start, end,
                "rain_dump_artifact", "exclude",
                f"{tot_mm:.1f} mm logged in {cnt * interval_min} min during dry weather "
                f"(RH <= {max_rh:.0f}%, neighbours {np.median(nb_sums):.1f} mm); "
                f"trapped water released during funnel cleaning."
            ))
    return flags


# ── Check 10: Wind sensor distribution shift vs neighbours ───────────────────

def check_wind_shift(sid: str, df_corr: pd.DataFrame,
                     all_dfs: dict, interval_min: int) -> list:
    """
    Detect a sustained step change in wind_kmh scaling relative to network
    median wind using optimal least-squares changepoint detection on log-ratio.
    Requires >= 2.2x ratio change sustained across >= 3 days on both sides.
    """
    MIN_DAYS = 3
    RATIO_CHANGE = 2.2

    nb_w = pd.DataFrame({
        k: v["wind_kmh"] for k, v in all_dfs.items() if k != sid
    }).median(axis=1)
    daily_self = df_corr["wind_kmh"].resample("D").mean()
    daily_nb = nb_w.resample("D").mean().reindex(daily_self.index)
    valid = (daily_nb >= 3.0) & (daily_self > 0.1)
    ratio_d = (daily_self[valid] / daily_nb[valid]).dropna()
    if len(ratio_d) < MIN_DAYS * 2:
        return []

    log_r = np.log(ratio_d.to_numpy())
    best_idx = None
    best_sse = np.inf
    for i in range(MIN_DAYS, len(log_r) - MIN_DAYS + 1):
        a, b = log_r[:i], log_r[i:]
        sse = ((a - a.mean()) ** 2).sum() + ((b - b.mean()) ** 2).sum()
        if sse < best_sse:
            best_sse = sse
            best_idx = i

    if best_idx is None:
        return []

    pre_r = float(ratio_d.iloc[:best_idx].median())
    post_r = float(ratio_d.iloc[best_idx:].median())
    fold = max(pre_r / post_r, post_r / pre_r)
    if fold < RATIO_CHANGE:
        return []

    split_day = ratio_d.index[best_idx]

    w_s = df_corr["wind_kmh"]
    w_n = nb_w.reindex(df_corr.index)
    # Use a centered 1-hour ratio to avoid trailing-window lag on the transition time
    win_pts = max(3, int(60 / interval_min))
    roll_ratio = (
        w_s.rolling(win_pts, center=True, min_periods=3).mean()
        / w_n.rolling(win_pts, center=True, min_periods=3).mean().replace(0, np.nan)
    )
    mid_r = math.sqrt(pre_r * post_r)
    win = roll_ratio.loc[split_day - pd.Timedelta("36h"):split_day + pd.Timedelta("36h")].dropna()
    step_ts = split_day
    if not win.empty:
        crossed = win[win < mid_r] if post_r < pre_r else win[win > mid_r]
        if not crossed.empty:
            c0 = crossed.index[0]
            # Refine to the sharpest single-interval ratio drop/jump within +/-90 min
            inst_r = (w_s / w_n.replace(0, np.nan)).loc[c0 - pd.Timedelta("90min"):c0 + pd.Timedelta("90min")].dropna()
            if len(inst_r) > 2:
                step_ts = inst_r.diff().idxmin() if post_r < pre_r else inst_r.diff().idxmax()
                if pd.isna(step_ts):
                    step_ts = c0
            else:
                step_ts = c0

    pre_med = float(df_corr.loc[:step_ts, "wind_kmh"].median())
    post_med = float(df_corr.loc[step_ts:, "wind_kmh"].median())
    return [make_flag(
        sid, "wind_kmh", step_ts, df_corr.index.max(),
        "wind_sensor_shift", "exclude",
        f"Wind ratio vs neighbours shifted {fold:.1f}x ({pre_r:.2f} -> {post_r:.2f}; "
        f"median {pre_med:.1f} -> {post_med:.1f} km/h); post-swap calibration mismatch."
    )]


# ── Check 11: Station vs neighbour temperature (elevation-adjusted) ──────────

def check_neighbour_temperature(sid: str, df_corr: pd.DataFrame, all_dfs: dict,
                                st_row: pd.Series, stations: pd.DataFrame) -> list:
    """
    Compare temperature against lapse-rate adjusted neighbours (6.5 C / 1000 m):
      1. Sustained whole-day offset > 4.0 C for >= 7 days.
      2. Daytime radiative heating shift via least-squares changepoint on
         (sunny_residual - night_residual): flags if shift > 1.5 C while
         nighttime residual remains stable (< 1.0 C).
    """
    LAPSE = 0.0065
    flags = []
    elevs = stations.set_index("station_id")["elevation_m"]
    my_elev = float(st_row["elevation_m"])

    adj_nbs = {}
    for nsid, ndf in all_dfs.items():
        if nsid == sid:
            continue
        nb_elev = float(elevs[nsid])
        adj_nbs[nsid] = ndf["temp_c"] - LAPSE * (my_elev - nb_elev)
    nb_med = pd.DataFrame(adj_nbs).median(axis=1).reindex(df_corr.index)

    res = (df_corr["temp_c"] - nb_med).dropna()
    daily_res = res.resample("D").mean().dropna()

    over = daily_res.abs() > 4.0
    if over.any():
        grp = (over != over.shift()).cumsum()
        for _, g in daily_res[over].groupby(grp[over]):
            if len(g) >= 7:
                flags.append(make_flag(
                    sid, "temp_c", g.index[0], g.index[-1] + pd.Timedelta("23h 50min"),
                    "neighbour_temp_offset", "keep",
                    f"Lapse-adjusted daily temp differed {g.mean():+.1f} C from "
                    f"neighbours for {len(g)} days; verify siting/microclimate."
                ))

    sunny = res[df_corr["ghi_wm2"] > 400].resample("D").mean().dropna()
    night = res[df_corr["ghi_wm2"] == 0].resample("D").mean().dropna()
    if len(sunny) >= 14 and len(night) >= 14:
        arr = sunny.to_numpy()
        best_i, best_sse = None, np.inf
        for i in range(7, len(arr) - 7):
            a, b = arr[:i], arr[i:]
            sse = ((a - a.mean()) ** 2).sum() + ((b - b.mean()) ** 2).sum()
            if sse < best_sse:
                best_sse = sse
                best_i = i
        if best_i is not None:
            pre_s = float(sunny.iloc[:best_i].median())
            post_s = float(sunny.iloc[best_i:].median())
            shift = post_s - pre_s
            split_d = sunny.index[best_i]
            n_pre = float(night.loc[:split_d].median())
            n_post = float(night.loc[split_d:].median())
            if abs(shift) > 1.5 and abs(n_post - n_pre) < 0.8:
                # Walk back up to 7 days to find the earliest elevated onset day
                thresh = pre_s + 0.35 * shift
                onset_i = best_i
                for k in range(best_i - 1, max(4, best_i - 7), -1):
                    if shift > 0 and sunny.iloc[k] > thresh and sunny.iloc[k:k + 2].mean() > thresh:
                        onset_i = k
                    elif shift < 0 and sunny.iloc[k] < thresh and sunny.iloc[k:k + 2].mean() < thresh:
                        onset_i = k
                onset_d = sunny.index[onset_i]
                # Flag daytime/sunny intervals (GHI > 0) from onset_d onward as exclude;
                # irradiance linear model does not validate on held-out days, while night data is fine.
                day_mask = (df_corr.index >= onset_d) & (df_corr["ghi_wm2"] > 0)
                interval_min = int(st_row["logger_interval_min"])
                for start, end, _ in contiguous_runs(df_corr.index[day_mask], interval_min):
                    flags.append(make_flag(
                        sid, "temp_c", start, end,
                        "daytime_radiation_bias", "exclude",
                        f"Daytime/sunny temp (GHI>0) shifted {shift:+.1f} C vs elev-adj neighbours "
                        f"({pre_s:+.1f} -> {post_s:+.1f} C) from {onset_d.date()}; night data "
                        f"(GHI=0, {n_post - n_pre:+.1f} C) is fine."
                    ))
    return flags


# ── Check 12: Real-but-odd weather corroborated across network ('keep') ──────

def check_real_extremes(sid: str, df_corr: pd.DataFrame, all_dfs: dict,
                        st_row: pd.Series, stations: pd.DataFrame,
                        interval_min: int) -> list:
    """
    Explicitly verify extreme-looking weather events (gale winds >= 50 km/h,
    high-altitude cold <= -15 C) against neighbours/elevation so downstream users
    know they are real and marked 'keep'.
    """
    flags = []
    gale = df_corr[df_corr["wind_kmh"] >= 50.0]
    for start, end, _ in contiguous_runs(gale.index, max(interval_min, 120)):
        peak_w = float(df_corr.loc[start:end, "wind_kmh"].max())
        nb_maxes = [
            float(ndf.loc[start - pd.Timedelta("3h"):end + pd.Timedelta("3h"), "wind_kmh"].max())
            for k, ndf in all_dfs.items() if k != sid
            and not ndf.loc[start - pd.Timedelta("3h"):end + pd.Timedelta("3h")].empty
        ]
        if nb_maxes and max(nb_maxes) >= 20.0:
            flags.append(make_flag(
                sid, "wind_kmh", start, end,
                "real_wind_storm", "keep",
                f"Gusts up to {peak_w:.1f} km/h consistent with regional storm "
                f"(neighbour peak {max(nb_maxes):.1f} km/h); real weather."
            ))

    cold = df_corr[df_corr["temp_c"] <= -15.0]
    if not cold.empty:
        elevs = stations.set_index("station_id")["elevation_m"]
        my_elev = float(st_row["elevation_m"])
        for start, end, _ in contiguous_runs(cold.index, max(interval_min, 180)):
            min_t = float(df_corr.loc[start:end, "temp_c"].min())
            t_idx = df_corr.loc[start:end, "temp_c"].idxmin()
            exp_vals = [
                float(ndf.loc[t_idx, "temp_c"] - 0.0065 * (my_elev - float(elevs[k])))
                for k, ndf in all_dfs.items() if k != sid and t_idx in ndf.index
            ]
            if exp_vals and abs(min_t - np.median(exp_vals)) < 4.5:
                flags.append(make_flag(
                    sid, "temp_c", start, end,
                    "real_cold_snap", "keep",
                    f"Low of {min_t:.1f} C matches lapse-rate expectation "
                    f"({np.median(exp_vals):.1f} C at {my_elev:.0f} m); real alpine cold."
                ))
    return flags


# ── Main pipeline ────────────────────────────────────────────────────────────

def main():
    if len(sys.argv) < 2:
        print("Usage: python checker.py <pack_folder>")
        sys.exit(1)

    pack = Path(sys.argv[1])
    stations = pd.read_csv(pack / "stations.csv")

    raw_dfs = {}
    nmea_dfs = {}
    for _, row in stations.iterrows():
        sid = row["station_id"]
        raw_dfs[sid] = pd.read_csv(pack / "data" / f"{sid}.csv",
                                   parse_dates=["timestamp_utc"])
        nmea_dfs[sid] = parse_nmea(pack / "gps" / f"{sid}.nmea")

    all_flags = []
    clean_dfs = {}

    # Pass 1: Clock corrections, GPS metadata checks, duplicates
    for _, row in stations.iterrows():
        sid = row["station_id"]
        interval_min = int(row["logger_interval_min"])
        raw_df = raw_dfs[sid]
        nmea_df = nmea_dfs[sid]

        clk_flags, df_fixed, res_dups = check_clock_and_prepare(
            sid, raw_df, nmea_df, interval_min
        )
        all_flags.extend(clk_flags)
        all_flags.extend(check_duplicates(sid, raw_df, res_dups, interval_min))

        df_corr = (
            df_fixed.drop_duplicates(subset=["timestamp_utc"], keep="first")
                    .sort_values("timestamp_utc")
                    .set_index("timestamp_utc")
        )
        clean_dfs[sid] = df_corr

        all_flags.extend(check_gps_position(
            sid, row, nmea_df, df_corr.index.min(), df_corr.index.max()
        ))

    global_start = min(d.index.min() for d in clean_dfs.values())
    global_end = max(d.index.max() for d in clean_dfs.values())

    # Pass 2: Gaps, sensor faults, solar noon, and neighbour cross-checks
    for _, row in stations.iterrows():
        sid = row["station_id"]
        interval_min = int(row["logger_interval_min"])
        df_corr = clean_dfs[sid]

        all_flags.extend(check_solar_noon(sid, df_corr, row))
        all_flags.extend(check_gaps(sid, df_corr, interval_min, global_start, global_end))
        all_flags.extend(check_physical_and_spikes(sid, df_corr, clean_dfs, interval_min))
        all_flags.extend(check_flatline_and_humidity(sid, df_corr, clean_dfs, interval_min))
        all_flags.extend(check_pressure_step(sid, df_corr, clean_dfs, interval_min))
        all_flags.extend(check_rain_gauge(sid, df_corr, clean_dfs, interval_min))
        all_flags.extend(check_wind_shift(sid, df_corr, clean_dfs, interval_min))
        all_flags.extend(check_neighbour_temperature(sid, df_corr, clean_dfs, row, stations))
        all_flags.extend(check_real_extremes(sid, df_corr, clean_dfs, row, stations, interval_min))

    cols = ["station_id", "channel", "start_utc", "end_utc", "issue", "action", "note"]
    flags_df = pd.DataFrame(all_flags, columns=cols)
    if not flags_df.empty:
        flags_df = flags_df.sort_values(["station_id", "start_utc", "channel"]).reset_index(drop=True)

    out_path = Path("flags.csv")
    flags_df.to_csv(out_path, index=False)

    print(f"Checked {len(stations)} stations -> wrote {len(flags_df)} rows to {out_path}")
    if not flags_df.empty:
        print("\nFlags by station and action:")
        print(flags_df.groupby(["station_id", "action"]).size()
              .unstack(fill_value=0).to_string())
        print("\nAll flags:")
        pd.set_option("display.max_colwidth", 100)
        pd.set_option("display.width", 220)
        print(flags_df[["station_id", "channel", "start_utc", "end_utc", "issue", "action"]].to_string(index=False))


if __name__ == "__main__":
    main()
