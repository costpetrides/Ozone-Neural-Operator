"""Download monthly hourly ERA5 forcing for the provisional Athens domain."""
import argparse
import calendar
from pathlib import Path
import cdsapi
import zipfile
import tempfile
import shutil
import xarray as xr

VARIABLES = [
    "2m_temperature", "2m_dewpoint_temperature", "surface_pressure",
    "10m_u_component_of_wind", "10m_v_component_of_wind",
    "surface_solar_radiation_downwards", "boundary_layer_height",
]

def request_for(year, month):
    return {
        "product_type": ["reanalysis"],
        "variable": VARIABLES,
        "year": [str(year)],
        "month": [f"{month:02d}"],
        "day": [f"{d:02d}" for d in range(1, calendar.monthrange(year, month)[1]+1)],
        "time": [f"{h:02d}:00" for h in range(24)],
        "area": [38.3, 23.4, 37.7, 24.0],
        "data_format": "netcdf",
        "download_format": "unarchived",
    }

def normalize(source, target):
    """Accept NetCDF or a ZIP containing compatible NetCDF datasets."""
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        folder = Path(folder)
        paths = []
        if zipfile.is_zipfile(source):
            with zipfile.ZipFile(source) as archive:
                for i, member in enumerate(archive.infolist()):
                    if not member.is_dir() and member.filename.lower().endswith(".nc"):
                        path = folder / f"{i}.nc"
                        with archive.open(member) as inp, path.open("wb") as out:
                            shutil.copyfileobj(inp, out)
                        paths.append(path)
        else:
            paths = [source]
        if not paths:
            raise ValueError("No NetCDF files in download")
        datasets = []
        try:
            for path in paths:
                with xr.open_dataset(path, engine="netcdf4") as ds:
                    datasets.append(ds.load())
            merged = xr.merge(datasets, join="exact", compat="no_conflicts")
            required = {"t2m", "d2m", "sp", "u10", "v10", "ssrd", "blh"}
            if not required.issubset(merged.data_vars):
                raise ValueError(f"Missing variables: {required-set(merged.data_vars)}")
            output = folder / "merged.nc"
            merged.to_netcdf(output)
            output.replace(target)
        finally:
            for ds in datasets:
                ds.close()

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--year", type=int, required=True)
    p.add_argument("--months", type=int, nargs="+", default=[5,6,7,8,9])
    p.add_argument("--output", type=Path, default=Path("data/raw/era5"))
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    if any(m not in range(1,13) for m in a.months):
        p.error("months must be 1 through 12")
    if a.dry_run:
        for m in a.months:
            print(request_for(a.year,m))
        return
    a.output.mkdir(parents=True, exist_ok=True)
    client = None
    for m in a.months:
        target = a.output / f"era5_athens_{a.year}_{m:02d}.nc"
        if target.exists():
            if not zipfile.is_zipfile(target):
                print(f"Existing file; skipping download: {target}")
                continue
            archive = target.with_suffix(".zip")
            if archive.exists():
                raise FileExistsError(archive)
            target.rename(archive)
        archive = target.with_suffix(".zip")
        if archive.exists():
            normalize(archive, target)
            continue
        temporary = target.with_suffix(".part")
        if client is None:
            client = cdsapi.Client()
        client.retrieve("reanalysis-era5-single-levels", request_for(a.year,m), str(temporary))
        if zipfile.is_zipfile(temporary):
            temporary.replace(archive)
            normalize(archive, target)
        else:
            normalize(temporary, target)
            temporary.unlink()

if __name__ == "__main__":
    main()
