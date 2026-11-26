"""Download monthly hourly ERA5 forcing for the provisional Athens domain."""
import argparse
import calendar
from pathlib import Path
from cdsapi.api import get_url_key_verify
from ecmwf.datastores import Client
import json
import signal
import uuid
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

COLLECTION = "reanalysis-era5-single-levels"

def save_job(path, request_id, request):
    temporary = path.with_suffix(".tmp")
    with temporary.open("w") as stream:
        json.dump({"id": request_id, "request": request}, stream)
        stream.flush()
        import os
        os.fsync(stream.fileno())
    temporary.replace(path)

def fetch_month(client, request, jobfile, temporary, adopt=None):
    if jobfile.exists():
        job = json.loads(jobfile.read_text())
        if job["request"] != request:
            raise ValueError(f"Request changed: {jobfile}")
        if adopt and adopt != job["id"]:
            raise ValueError("Different saved request ID")
        remote = client.get_remote(job["id"])
        print(f"Resuming {job['id']}", flush=True)
    elif adopt:
        remote = client.get_remote(adopt)
        if remote.collection_id != COLLECTION or remote.request != request:
            raise ValueError("Existing remote request does not match the requested month/parameters")
        save_job(jobfile, adopt, request)
    else:
        # Defer Ctrl-C until the returned ID is safely recorded.
        old = signal.signal(signal.SIGINT, signal.SIG_IGN)
        try:
            remote = client.submit(COLLECTION, request)
            save_job(jobfile, remote.request_id, request)
        finally:
            signal.signal(signal.SIGINT, old)
        print(f"Saved request ID: {remote.request_id}", flush=True)
    print(f"Remote status: {remote.status}", flush=True)
    if remote.status in {"failed", "rejected", "dismissed"}:
        raise RuntimeError(f"Remote request ended: {remote.status}; inspect CDS before retrying: {jobfile}")
    remote.download(str(temporary))

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--year", type=int, required=True)
    p.add_argument("--months", type=int, nargs="+", default=[5,6,7,8,9])
    p.add_argument("--output", type=Path, default=Path("data/raw/era5"))
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--resume-id", type=lambda s: str(uuid.UUID(s)), help="Adopt an existing CDS request; requires exactly one month")
    a = p.parse_args()
    if a.resume_id and len(a.months) != 1:
        p.error("--resume-id requires exactly one month")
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
        jobfile = target.with_suffix(".request.json")
        if client is None:
            url, key, verify = get_url_key_verify(None, None, None)
            client = Client(url=url, key=key, verify=verify, cleanup=False)
        fetch_month(client, request_for(a.year,m), jobfile, temporary, a.resume_id)
        if zipfile.is_zipfile(temporary):
            temporary.replace(archive)
            normalize(archive, target)
        else:
            normalize(temporary, target)
            temporary.unlink()

if __name__ == "__main__":
    main()
