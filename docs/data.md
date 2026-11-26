# Data inventory

| Source | Purpose | Status |
|---|---|---|
| [ERA5 single levels](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels) | hourly T, dewpoint, surface pressure, winds, surface solar radiation, boundary-layer height | download script provided; not executed |
| [CAMS European air quality reanalyses](https://ads.atmosphere.copernicus.eu/datasets/cams-europe-air-quality-reanalyses) | regional background concentrations; not independent observations | access and variable coverage to verify |
| [EEA air quality](https://www.eea.europa.eu/en/datahub) | station-level O3, NO2, NO where available | station coverage to verify |
| [CAMS emissions](https://www.ecmwf.int/en/forecasts/datasets/cams-global-emission-inventories) | sectoral NOx and NMVOC emissions | regional inventory version, temporal profiles and VOC speciation to verify |
| [AtChem2](https://github.com/AtChem/AtChem2) / [MCM](https://mcm.york.ac.uk/) | reference chemistry | integration pending |
| [ACTRIS](https://data.actris.eu/) | VOC and photolysis observations where available | Athens access unconfirmed |

ERA5 solar radiation is not a photolysis rate; use a documented photolysis parameterisation or observations. CAMS grid cells are not station measurements. Retain provenance, units, UTC time, licence and checksums for each downloaded file. Raw files remain local.
