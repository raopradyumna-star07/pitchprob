# pitchprob

Football pitch probability modeling and evaluation.

## Project layout

- `configs/`: experiment configuration
- `data/raw/`: source data (kept out of Git except for its placeholder)
- `data/processed/`: generated data (kept out of Git except for its placeholder)
- `pitchprob/`: Python package for data pipelines, baselines, models, probabilistic methods, and evaluation
- `experiments/`: experiment notes and configuration
- `tests/`: automated checks
- `scripts/`: command-line utilities
- `app/`: application code

## Setup

```bash
python -m venv .venv
# Activate the environment, then:
pip install -e '.[dev]'
```

The data pipeline modules are starter interfaces; implementation and dataset-specific choices can be added as the project develops.