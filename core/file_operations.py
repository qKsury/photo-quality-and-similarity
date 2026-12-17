from pathlib import Path
import shutil


def copy_images(paths: list[Path], destination: Path) -> list[Path]:
    destination = Path(destination)

    if not destination.is_dir():
        raise NotADirectoryError(
            f"Папка назначения не найдена: {destination}"
        )

    copied_paths = []

    for source in paths:
        source = Path(source)

        if not source.is_file():
            raise FileNotFoundError(f"Файл не найден: {source}")

        target = destination / source.name
        counter = 1

        while True:
            try:
                with source.open("rb") as source_file:
                    with target.open("xb") as target_file:
                        shutil.copyfileobj(source_file, target_file)

                break

            except FileExistsError:
                target = destination / (
                    f"{source.stem}_{counter}{source.suffix}"
                )
                counter += 1

        shutil.copystat(source, target)
        copied_paths.append(target)

    return copied_paths