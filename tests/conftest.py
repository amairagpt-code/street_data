import pandas as pd
import pytest


@pytest.fixture
def crashes():
    return pd.DataFrame(
        {
            "ST_CASE": [1, 2, 3, 4],
            "YEAR": [2019, 2024, 2024, 2024],
            "YEAR_STR": ["2019", "2024", "2024", "2024"],
            "STATE": [6, 6, 48, 6],
            "COUNTY": [1, 1, 1, 1],
            "STATE_NAME": ["California", "California", "Texas", "California"],
            "MONTH": [1, 2, 3, 4],
            "DAY": [1, 2, 3, 4],
            "HOUR": [0, 12, 23, 99],
            "HOUR_STR": ["00:00", "12:00", "23:00", "Unknown"],
            "FATALS": [2, 3, 1, 1],
            "DRUNK_DR": [0, 1, 0, 0],
            "PEDS": [1, 0, 1, 0],
            "PBICYC": [0, 1, 0, 0],
            "HAS_CHILD": [1, 0, 0, 0],
            "HAS_YOUTH": [0, 1, 0, 0],
            "HAS_ADULT": [1, 1, 1, 1],
            "HAS_OLDER": [0, 0, 1, 0],
            "x": [1.0, 2.0, 3.0, 4.0],
            "y": [0.0, 0.0, 0.0, 0.0],
            "color": ["#ff4444"] * 4,
        }
    )
