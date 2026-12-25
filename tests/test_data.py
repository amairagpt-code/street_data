import pandas as pd
import pytest

from fars.constants import DOT_LIMIT
from fars.data import CrashDataset, CrashFilters, state_rankings
from fars.maps import to_source
from fars.search import map_bounds


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ({}, [1, 2, 3]),
        ({"hours": (12, 23)}, [2, 3]),
        ({"hours": (0, 0)}, [1]),
        ({"state": "Texas", "pedestrian": "Pedestrian Involved"}, [3]),
        ({"drunk": "No Drunk Drivers", "cyclist": "No Cyclist"}, [1, 3]),
        (
            {
                "drunk": "Drunk Drivers Involved",
                "cyclist": "Cyclist Involved",
                "pedestrian": "No Pedestrian",
            },
            [2],
        ),
        ({"age": "Child (0-15)"}, [1]),
        ({"age": "Youth (16-20)"}, [2]),
        ({"age": "Adult (21-59)"}, [1, 2, 3]),
        ({"age": "Older Adult (60+)"}, [3]),
        ({"state": "Texas", "age": "Child (0-15)"}, []),
    ],
)
def test_combined_filters(crashes, options, expected):
    dataset = CrashDataset(crashes)
    result = dataset.select(CrashFilters(year="2019-2024", **options))
    assert result.ST_CASE.tolist() == expected
    assert len(dataset.rows("All")) == 4


def test_unsupported_year_and_empty_cache(crashes):
    dataset = CrashDataset(crashes)
    assert dataset.select(CrashFilters(year="2021")).empty
    assert dataset.rows("2020-2022").empty
    with pytest.raises(ValueError, match="no crashes"):
        CrashDataset(crashes.iloc[:0])


def test_sampling_only_affects_rendered_points(crashes):
    rows = pd.concat([crashes] * (DOT_LIMIT // len(crashes) + 1), ignore_index=True)
    rows["x"] = range(len(rows))
    sampled = to_source(rows)
    assert len(sampled["x"]) == DOT_LIMIT
    assert sampled["x"] == rows.sample(DOT_LIMIT, random_state=42).x.tolist()
    assert len(to_source(rows, limit=False)["x"]) == len(rows)


def test_rankings(crashes):
    assert state_rankings(crashes, False).to_dict() == {"California": 3, "Texas": 1}
    large = pd.concat([crashes] * 1000)
    assert state_rankings(large, True).to_dict() == {"California": 7.59, "Texas": 3.43}


@pytest.mark.parametrize(
    ("kind", "radius"),
    [("state", 350000), ("administrative", 25000), ("town", 10000), ("house", 1500)],
)
def test_search_radius(kind, radius):
    x, y = map_bounds({"lat": "0", "lon": "0", "type": kind, "class": "boundary"})
    assert x == pytest.approx((-radius, radius))
    assert y == pytest.approx((-radius, radius))
