"""Independent optical oracle: QA and signed reflectance are not vegetation."""
import numpy as np
import pytest

from area_data import optical_numbers


@pytest.mark.parametrize(
    ("red", "nir", "expected"),
    [
        (2023, 3317, 1294 / 3340),
        (1000, 3000, 1.0),
        (3000, 1000, -1.0),
        (990, 970, None),
        (999, 3000, None),
        (3000, 999, None),
        (0, 3000, None),
        (1000, 1000, None),
        (2000, 65535, None),
        (65535, 2000, None),
        (2000, 4000, 0.5),
    ],
)
def test_native_ndvi_oracle(red, nir, expected):
    # SCL is deliberately clear to test independent DN guards.
    stats = optical_numbers(
        np.array([[4]]), np.array([[red]]), np.array([[nir]]),
        np.array([[True]]), -1000, -1000, 10000, 0.5
    )
    if expected is None:
        assert stats["mean"] is None
        assert stats["valid_ndvi"] == 0
    else:
        assert stats["mean"] == pytest.approx(expected, abs=1e-6)
        assert stats["valid_ndvi"] == 1
        assert stats["green"] == int(expected >= 0.5)
