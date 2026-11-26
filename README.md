# Ozone Neural Operator

Research hypothesis: sensitivity-aware physics-informed neural operators improve the prediction of tropospheric ozone responses to NOx and VOC emission perturbations under unseen transient meteorology.

## Initial study
Athens, Greece; May–September 2022–2024. This is a proposed scope, not a validated atmospheric model. See [protocol](docs/protocol.md) and [data inventory](docs/data.md).

## Setup
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/download_era5.py --year 2023
```
Configure the CDS API using the official account instructions and accept the dataset licence first. Do not commit credentials or raw datasets. The download script requests monthly files and does not require machine learning.

## Status
Initial data acquisition scaffold. No data have been downloaded, no chemistry solver has been validated and no neural model has been trained. Novelty and publication potential remain hypotheses.
