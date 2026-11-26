"""Download monthly hourly ERA5 forcing for the provisional Athens domain."""
import argparse
import calendar
from pathlib import Path
import cdsapi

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
    client = cdsapi.Client()
    for m in a.months:
        target = a.output / f"era5_athens_{a.year}_{m:02d}.nc"
        if target.exists():
            raise FileExistsError(f"Verify existing file before rerunning: {target}")
        temporary = target.with_suffix(".part")
        client.retrieve("reanalysis-era5-single-levels", request_for(a.year,m), str(temporary))
        temporary.replace(target)

if __name__ == "__main__":
    main()
