"""Validate and combine available monthly ERA5 forcing without filling gaps."""
import argparse
import calendar
from pathlib import Path
import re
import tempfile
import numpy as np
import xarray as xr

VARIABLES = ("t2m", "d2m", "sp", "u10", "v10", "blh", "ssrd")
DIMS = ("valid_time", "latitude", "longitude")

def load_month(path):
    match = re.fullmatch(r"era5_athens_(\d{4})_(\d{2})\.nc", path.name)
    year, month = map(int, match.groups())
    start = np.datetime64(f"{year:04d}-{month:02d}-01T00", "h")
    expected = start + np.arange(24 * calendar.monthrange(year, month)[1]).astype("timedelta64[h]")
    with xr.open_dataset(path) as raw:
        ds = raw[list(VARIABLES)].reset_coords(drop=True).load()
    if not np.array_equal(ds.valid_time.values, expected):
        raise ValueError(f"{path}: missing, duplicate or out-of-order hours")
    for dim in ("latitude", "longitude"):
        coord = ds[dim].values
        if not np.all(np.isfinite(coord)) or len(np.unique(coord)) != len(coord):
            raise ValueError(f"{path}: invalid {dim}")
    for v in VARIABLES:
        if ds[v].dims != DIMS or not np.isfinite(ds[v].values).all():
            raise ValueError(f"{path}: invalid dimensions or nonfinite values in {v}")
    for v, units in {"t2m":"K", "d2m":"K", "sp":"Pa", "u10":"m s**-1", "v10":"m s**-1", "blh":"m", "ssrd":"J m**-2"}.items():
        print(f"  {v}: units={ds[v].attrs.get('units', 'unknown')}; expected {units}")
    # The temperature-based formula uses saturation over liquid water.
    for v in ("t2m", "d2m"):
        if ds[v].attrs.get("units") != "K":
            raise ValueError(f"{path}: expected Kelvin for {v}")
        if not ((ds[v] > 150) & (ds[v] < 350)).all().item():
            raise ValueError(f"{path}: implausible {v}")
    for v in ("u10", "v10"):
        if ds[v].attrs.get("units") not in ("m s**-1", "m s-1", "m/s", "m s^-1"):
            raise ValueError(f"{path}: unexpected wind units for {v}")
    tc = ds.t2m - 273.15
    td = ds.d2m - 273.15
    ds["rh"] = 100 * np.exp(17.67 * td / (td + 243.5) - 17.67 * tc / (tc + 243.5))
    ds.rh.attrs = {"units":"%", "long_name":"Relative humidity over liquid water", "comment":"Magnus approximation; not clipped"}
    ds["ws"] = np.hypot(ds.u10, ds.v10)
    ds.ws.attrs = {"units":"m s-1", "long_name":"10 m wind speed"}
    if not np.isfinite(ds.rh.values).all() or not np.isfinite(ds.ws.values).all():
        raise ValueError(f"{path}: nonfinite derived features")
    print(f"  RH range: {float(ds.rh.min()):.2f} to {float(ds.rh.max()):.2f} %")
    return ds

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, default=Path("data/raw/era5"))
    p.add_argument("--output", type=Path, default=Path("data/processed/era5/era5_athens.nc"))
    a = p.parse_args()
    paths = sorted(a.input.glob("era5_athens_????_??.nc"))
    if not paths:
        p.error("No monthly ERA5 NetCDF files found")
    if a.output.resolve().is_relative_to(a.input.resolve()):
        p.error("Output must be outside the raw input directory")
    datasets = []
    for path in paths:
        print(f"Validating {path.name}", flush=True)
        datasets.append(load_month(path))
    ds = xr.concat(datasets, dim="valid_time", join="exact", combine_attrs="drop_conflicts").sortby("valid_time")
    time = ds.valid_time.values
    delta = np.diff(time)
    if np.any(delta <= np.timedelta64(0, "h")):
        raise ValueError("Duplicate or non-increasing timestamps")
    gaps = np.flatnonzero(delta != np.timedelta64(1, "h"))
    starts = np.r_[0, gaps + 1]
    segment = np.cumsum(np.r_[True, delta != np.timedelta64(1, "h")]) - 1
    ds = ds.assign_coords(segment_id=("valid_time", segment.astype("int32")))
    ds.segment_id.attrs["comment"] = "Never construct temporal windows across segment boundaries"
    ds.attrs.update({"time_reference":"UTC", "source_files":", ".join(p.name for p in paths), "radiation_note":"Original ssrd retained; accumulation convention must be verified before conversion"})
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.output.parent) as tmp:
        out = Path(tmp) / "processed.nc"
        ds.to_netcdf(out)
        out.replace(a.output)
    print(f"Saved {a.output}")
    print(f"Months: {len(paths)}; hours: {len(time)}; continuous segments: {len(starts)}")
    for i, (first, end) in enumerate(zip(starts, np.r_[gaps + 1, len(time)])):
        print(f"Segment {i}: {time[first]} to {time[end-1]} ({end-first} hours)")
    print("No temporal gap filling, spatial upsampling or statistical scaling performed.")

if __name__ == "__main__":
    main()
