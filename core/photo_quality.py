from pathlib import Path

import pyiqa
import torch
from PIL import Image, ImageOps

MAX_SIDE = 512


def create_quality_model():
    device = "cuda" if torch.cuda.is_available() else "cpu"

    model = pyiqa.create_metric("musiq", device=device)
    model.eval()

    return model


def _load_for_scoring(path: Path) -> Image.Image:
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image)
        image = image.convert("RGB")
        longest = max(image.size)
        if longest > MAX_SIDE:
            scale = MAX_SIDE / longest
            size = (
                max(1, round(image.width * scale)),
                max(1, round(image.height * scale)),
            )
            image = image.resize(size, Image.Resampling.LANCZOS)
        return image


def get_quality_score(path: Path, model) -> float:
    with torch.no_grad():
        score = model(_load_for_scoring(Path(path)))

    return float(score.item())
