import random

import numpy as np
import pytest

from pitchprob.data.reproducibility import set_global_seed


def test_global_seed_repeats_python_and_numpy_sequences():
    set_global_seed(17)
    expected = (random.random(), np.random.random())
    set_global_seed(17)
    assert (random.random(), np.random.random()) == expected


def test_global_seed_rejects_negative_values():
    with pytest.raises(ValueError, match="non-negative"):
        set_global_seed(-1)
