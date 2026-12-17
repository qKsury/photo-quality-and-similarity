from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps
from sentence_transformers import SentenceTransformer

from core.metadata import get_metadata


CLIP_WEIGHT = 0.9
HISTOGRAM_WEIGHT = 0.05
MASK_WEIGHT = 0.05


def create_similarity_model() -> SentenceTransformer:

    return SentenceTransformer("clip-ViT-B-16")


def load_image(path: Path) -> Image.Image:

    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image)
        return image.convert("RGB")


def get_embedding(
    image: Image.Image,
    model: SentenceTransformer,
) -> np.ndarray:
    return model.encode(image)


def get_taken_time(path: Path) -> datetime | None:

    metadata = get_metadata(path)
    date_taken = metadata["date_taken"]

    if date_taken is None:
        return None

    try:
        return datetime.strptime(date_taken, "%Y:%m:%d %H:%M:%S")
    except (ValueError, TypeError):
        return None


def get_histogram(image: Image.Image) -> np.ndarray:

    rgb_image = np.array(image)
    hsv_image = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2HSV)

    histogram = cv2.calcHist(
        [hsv_image],
        [0, 1],
        None,
        [50, 60],
        [0, 180, 0, 256],
    )


    histogram_sum = histogram.sum()

    if histogram_sum > 0:
        histogram = histogram / histogram_sum

    return histogram


def get_mask(image: Image.Image) -> np.ndarray:

    rgb_image = np.array(image)
    gray_image = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2GRAY)

    resized = cv2.resize(
        gray_image,
        (256, 256),
        interpolation=cv2.INTER_AREA,
    )

    _, mask = cv2.threshold(
        resized,
        0,
        255,
        cv2.THRESH_BINARY + cv2.THRESH_OTSU,
    )

    return mask > 0


def cosine_distance(
    vector1: np.ndarray,
    vector2: np.ndarray,
) -> float:

    norm1 = np.linalg.norm(vector1)
    norm2 = np.linalg.norm(vector2)

    if norm1 == 0 or norm2 == 0:
        raise ValueError("Невозможно сравнить нулевой вектор CLIP")

    similarity = np.dot(vector1, vector2) / (norm1 * norm2)


    similarity = np.clip(similarity, -1.0, 1.0)

    return float(1 - similarity)


def histogram_distance(
    histogram1: np.ndarray,
    histogram2: np.ndarray,
) -> float:

    distance = cv2.compareHist(
        histogram1,
        histogram2,
        cv2.HISTCMP_BHATTACHARYYA,
    )

    return float(np.clip(distance, 0.0, 1.0))


def mask_distance(
    mask1: np.ndarray,
    mask2: np.ndarray,
) -> float:

    intersection = np.logical_and(mask1, mask2).sum()
    union = np.logical_or(mask1, mask2).sum()

    if union == 0:
        return 0.0

    iou = intersection / union

    return float(1 - iou)


def combined_distance(
    clip_distance: float,
    color_distance: float,
    composition_distance: float,
) -> float:

    normalized_clip_distance = clip_distance / 2

    result = (
        CLIP_WEIGHT * normalized_clip_distance
        + HISTOGRAM_WEIGHT * color_distance
        + MASK_WEIGHT * composition_distance
    )

    return float(result)


def calculate_pair_distances(
    paths: list[Path],
    model: SentenceTransformer,
    max_time_difference: int = 7 * 60,
) -> list[tuple[Path, Path, float]]:

    if max_time_difference < 0:
        raise ValueError("Разница во времени не может быть отрицательной")

    photo_data = {}


    for path in paths:
        image = load_image(path)

        try:
            photo_data[path] = {
                "embedding": get_embedding(image, model),
                "histogram": get_histogram(image),
                "mask": get_mask(image),
                "taken_time": get_taken_time(path),
            }
        finally:
            image.close()

    pairs = []

    for i in range(len(paths)):
        for j in range(i + 1, len(paths)):
            path1 = paths[i]
            path2 = paths[j]

            data1 = photo_data[path1]
            data2 = photo_data[path2]

            time1 = data1["taken_time"]
            time2 = data2["taken_time"]

            if time1 is not None and time2 is not None:
                seconds = abs((time1 - time2).total_seconds())

                if seconds > max_time_difference:
                    continue

            clip = cosine_distance(
                data1["embedding"],
                data2["embedding"],
            )

            color = histogram_distance(
                data1["histogram"],
                data2["histogram"],
            )

            composition = mask_distance(
                data1["mask"],
                data2["mask"],
            )

            distance = combined_distance(
                clip,
                color,
                composition,
            )

            pairs.append((path1, path2, distance))

    return pairs


def filter_similar_pairs(
    pairs: list[tuple[Path, Path, float]],
    threshold: float = 0.18,
) -> list[tuple[Path, Path, float]]:

    similar_pairs = []

    for path1, path2, distance in pairs:
        if distance <= threshold:
            similar_pairs.append((path1, path2, distance))

    return sorted(similar_pairs, key=lambda pair: pair[2])


def build_clusters(
    pairs: list[tuple[Path, Path, float]],
) -> list[list[Path]]:
    parent: dict[Path, Path] = {}
    members: dict[Path, list[Path]] = {}

    def find(path: Path) -> Path:
        root = path
        while parent[root] != root:
            root = parent[root]
        while parent[path] != root:
            parent[path], path = root, parent[path]
        return root

    for path1, path2, _ in pairs:
        for path in (path1, path2):
            if path not in parent:
                parent[path] = path
                members[path] = [path]
        root1 = find(path1)
        root2 = find(path2)
        if root1 != root2:
            parent[root2] = root1
            members[root1].extend(members[root2])
            del members[root2]

    return [
        sorted(cluster, key=lambda path: path.name.casefold())
        for cluster in sorted(
            members.values(),
            key=lambda cluster: min(path.name.casefold() for path in cluster),
        )
    ]
