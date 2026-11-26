from scripts.download_era5 import request_for

def test_leap_year():
    assert len(request_for(2024,2)["day"]) == 29

def test_hourly():
    assert len(request_for(2023,7)["time"]) == 24
