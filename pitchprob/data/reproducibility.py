"""Deterministic random-state initialization for future stochastic research steps."""

from __future__ import annotations

import logging
import random

LOGGER = logging.getLogger(__name__)


def set_global_seed(seed: int) -> None:
    """Seed Python and NumPy global random generators and log the chosen seed."""
    if seed < 0:
        raise ValueError("random seed must be a non-negative integer")
    random.seed(seed)
    try:
        import numpy as np
    except ImportError:
        LOGGER.info("Initialized Python random seed %d (NumPy is not installed)", seed)
    else:
        np.random.seed(seed)
        LOGGER.info("Initialized Python and NumPy random seeds to %d", seed)
