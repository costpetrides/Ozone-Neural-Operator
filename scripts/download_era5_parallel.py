"""Run independent monthly ERA5 downloads with bounded process concurrency."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--years", nargs="+", type=int, default=[2022, 2023, 2024])
    p.add_argument("--months", nargs="+", type=int, default=[5, 6, 7, 8, 9])
    p.add_argument("--workers", type=int, default=2, choices=[1, 2, 3])
    a = p.parse_args()
    if any(not 1 <= m <= 12 for m in a.months):
        p.error("months must be 1 through 12")
    jobs = list(dict.fromkeys((y, m) for y in a.years for m in a.months))
    output = ROOT / "data/raw/era5"
    logs = output / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    def target(job):
        y, m = job
        return output / f"era5_athens_{y}_{m:02d}.nc"
    def progress():
        n = sum(target(j).is_file() for j in jobs)
        filled = 30 * n // len(jobs)
        print(f"[{'#'*filled}{'-'*(30-filled)}] {n}/{len(jobs)} ({100*n/len(jobs):.1f}%)", flush=True)
    def run(job):
        y, m = job
        log = logs / f"{y}_{m:02d}.log"
        with log.open("a") as stream:
            print(f"Starting {y}-{m:02d}; log: {log.name}", flush=True)
            result = subprocess.run([sys.executable, "-u", str(ROOT / "scripts/download_era5.py"),
                                     "--year", str(y), "--months", str(m)],
                                    cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
        return result.returncode == 0 and target(job).is_file()
    # Existing requests get priority; the original downloader handles resumption.
    jobs.sort(key=lambda j: not target(j).with_suffix(".request.json").exists())
    progress()
    failed = []
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        futures = {pool.submit(run, j): j for j in jobs}
        for future in as_completed(futures):
            j = futures[future]
            try:
                ok = future.result()
            except Exception as exc:
                print(f"{j}: {exc}", flush=True)
                ok = False
            if not ok:
                failed.append(j)
            print(f"{j[0]}-{j[1]:02d}: {'ready' if ok else 'failed; inspect log'}", flush=True)
            progress()
    if failed:
        print(f"Failed months: {failed}", flush=True)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
