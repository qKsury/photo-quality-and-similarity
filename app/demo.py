

import shutil
from pathlib import Path

from .config import EXTENSIONS


def load_images(folder: Path) -> list[Path]:
    return sorted(
        (p for p in folder.iterdir() if p.suffix.lower() in EXTENSIONS and p.is_file()),
        key=lambda p: p.name.casefold(),
    )


def get_metadata(path: Path) -> dict:
    from PIL import Image

    with Image.open(path) as image:
        exif = image.getexif()
        fields = dict(exif)
        if 34665 in exif:
            fields.update(exif.get_ifd(34665))
        exposure = fields.get(33434)
        if hasattr(exposure, "denominator") and exposure.denominator != 0:
            exposure = f"{exposure.numerator}/{exposure.denominator}"
        aperture = fields.get(33437)
        return {
            "iso": fields.get(34855),
            "exposure_time": exposure,
            "f_number": float(aperture) if aperture is not None else None,
            "date_taken": fields.get(36867),
        }


def copy_images(paths: list[Path], destination: Path) -> list[Path]:
    copies = []
    for path in paths:
        index = 0
        with path.open("rb") as src:
            while True:
                name = path.name if index == 0 else f"{path.stem}_{index}{path.suffix}"
                target = destination / name
                try:
                    output = target.open("xb")
                    break
                except FileExistsError:
                    index += 1
            with output:
                shutil.copyfileobj(src, output)
        copies.append(target)
    return copies
