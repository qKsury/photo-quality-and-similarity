from pathlib import Path


def load_images(folder: Path) -> list[Path]:
    fldr = Path(folder)
    all_imgs = []
    for file in fldr.glob("*.*"):
        if file.suffix.lower() not in [".jpg", ".jpeg", '.png'] or not file.is_file():
            continue
        all_imgs.append(file)
    return sorted(all_imgs, key=lambda file: file.name)