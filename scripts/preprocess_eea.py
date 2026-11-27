"""Prepare EEA E1a hourly observations; retain provenance and flag overlaps."""
import argparse
from io import BytesIO
from pathlib import Path
import hashlib
import zipfile
import numpy as np
import pandas as pd

CODES = {1:"SO2",5:"PM10",7:"O3",8:"NO2",10:"CO",20:"C6H6",38:"NO",6001:"PM2.5"}
CORE = ["O3","NO","NO2","CO","C6H6"]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, default=Path("data/raw/eea/ParquetFiles.zip"))
    p.add_argument("--output", type=Path, default=Path("data/processed/eea"))
    a = p.parse_args()
    if a.output.resolve().is_relative_to(a.input.parent.resolve()):
        p.error("Output must be outside raw EEA directory")
    frames = []
    with zipfile.ZipFile(a.input) as z:
        for name in sorted(z.namelist()):
            if name.endswith(".parquet") and name.startswith("E1a/"):
                df = pd.read_parquet(BytesIO(z.read(name)))
                df["source_file"] = name
                frames.append(df)
    if not frames:
        raise ValueError("No E1a Parquet files")
    df = pd.concat(frames, ignore_index=True)
    df["species"] = df.Pollutant.map(CODES)
    df["station"] = df.Samplingpoint.str.extract(r"(GR\d+A)")
    df = df.loc[df.AggType.eq("hour") & df.species.notna() & df.station.notna()].copy()
    # EEA download service documents fixed UTC+1 for hourly data.
    for col in ["Start","End"]:
        t = pd.to_datetime(df[col], errors="raise")
        if t.dt.tz is not None:
            raise ValueError("Unexpected timezone-aware input; inspect before conversion")
        df[col.lower()+"_utc"] = t - pd.Timedelta(hours=1)
    t = df.start_utc
    df = df.loc[t.dt.year.isin([2022,2023,2024]) & t.dt.month.isin([5,6,7,8,9])].copy()
    df["value_ug_m3"] = pd.to_numeric(df.Value, errors="coerce").astype(float)
    unknown = set(df.Unit.unique()) - {"ug.m-3","mg.m-3"}
    if unknown:
        raise ValueError(f"Unknown units: {unknown}")
    df["valid"] = (df.Validity.eq(1) & df.Verification.eq(1) &
                   np.isfinite(df.value_ug_m3) & df.value_ug_m3.ne(-9999) &
                   (df.end_utc-df.start_utc).eq(pd.Timedelta(hours=1)) &
                   df.start_utc.eq(df.start_utc.dt.floor("h")))
    df.loc[df.Unit.eq("mg.m-3"),"value_ug_m3"] *= 1000
    df["negative_valid"] = df.valid & df.value_ug_m3.lt(0)
    a.output.mkdir(parents=True, exist_ok=True)
    summary = df.groupby(["station","species"]).valid.agg(["size","sum"]).rename(columns={"size":"reported","sum":"valid"})
    summary.to_csv(a.output/"reported_coverage.csv")
    good = df.loc[df.valid].copy()
    good.to_parquet(a.output/"valid_sampling_points.parquet", index=False)
    # Do not average conflicting instruments or silently select one.
    keys = ["station","species","start_utc"]
    counts = good.groupby(keys).value_ug_m3.nunique()
    conflicts = counts[counts.gt(1)].reset_index(name="distinct_values")
    conflicts.to_csv(a.output/"overlap_conflicts.csv", index=False)
    unique = good.merge(conflicts[keys].assign(conflict=True), on=keys, how="left")
    unique = unique.loc[unique.conflict.isna()].drop_duplicates(keys)
    wide = unique.pivot(index=["station","start_utc"],columns="species",values="value_ug_m3")
    wide = wide.reindex(columns=list(CODES.values())).sort_index()
    wide.to_parquet(a.output/"hourly_station_utc.parquet")
    availability = wide.notna().groupby(level="station").sum()
    availability["O3_NO_NO2_joint"] = wide[CORE[:3]].notna().all(axis=1).groupby(level="station").sum()
    availability["O3_NO_NO2_CO_joint"] = wide[CORE[:4]].notna().all(axis=1).groupby(level="station").sum()
    availability["all_five_joint"] = wide[CORE].notna().all(axis=1).groupby(level="station").sum()
    availability.to_csv(a.output/"station_coverage.csv")
    (a.output/"provenance.txt").write_text(
        f"Source: {a.input.name}\nSHA256: {hashlib.sha256(a.input.read_bytes()).hexdigest()}\n"
        "Hourly E1a; fixed UTC+1 converted to UTC; timestamps label interval start.\n"
        "Units: ug/m3. Validity=1 and Verification=1. Negative valid readings retained for review.\n"
        "Conflicting station/species/hour values excluded from station table, retained in sampling-point table.\n"
        "No imputation or spatial interpolation. Station metadata not yet verified.\n")
    print(f"Files: {len(frames)}; valid sampling-point rows: {len(good)}")
    print(f"Conflicting station/species/hours: {len(conflicts)}; negative valid rows: {int(df.negative_valid.sum())}")
    print("\nUnique valid hours and simultaneous coverage:")
    print(availability.to_string())
    print(f"Saved outputs to {a.output}")

if __name__ == "__main__":
    main()
