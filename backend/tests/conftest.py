import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from livelihood.config import DEMO_DIR  # noqa: E402
from livelihood.data.synthetic import generate  # noqa: E402


@pytest.fixture(scope="session")
def demo_raw():
    df, truth = generate(n=600, seed=7)
    return df, truth


@pytest.fixture(scope="session")
def demo_file():
    return pd.read_csv(DEMO_DIR / "households_SYNTHETIC_DEMO.csv")
