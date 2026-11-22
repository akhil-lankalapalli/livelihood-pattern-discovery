"""Mandatory benchmark: conventional grouping by primary occupation only.

Each household goes to the sector of its reported primary occupation
(Agriculture, Livestock, Labour, Business, Manufacturing, Services). Households whose primary
occupation is missing or invalid go to "Not recorded", which is kept visible rather than guessed.
"""
import numpy as np

from .config import ACTIVITIES, SECTORS


def sector_of(occupation):
    if isinstance(occupation, str) and occupation in ACTIVITIES:
        return ACTIVITIES[occupation]["sector"]
    return "Not recorded"


def baseline_labels(df):
    names = df.primary_occupation.map(sector_of)
    order = SECTORS + ["Not recorded"]
    codes = names.map({n: i for i, n in enumerate(order)}).to_numpy()
    # "Not recorded" is treated as noise (-1) in metrics, the same way HDBSCAN noise is.
    codes = np.where(names.to_numpy() == "Not recorded", -1, codes)
    return codes, names.to_numpy(), order
