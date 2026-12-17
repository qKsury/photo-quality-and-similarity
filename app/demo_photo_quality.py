import time
from pathlib import Path


def create_quality_model():
    return (82.3, 54.7, 31.2, 73.9, 65.4, 91.8, 44.6, 25.9, 78.1)


def get_quality_score(path: Path, model) -> float:
    time.sleep(0.06)
    return model[sum(map(ord, path.stem)) % len(model)]
