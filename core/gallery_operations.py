from pathlib import Path


def filter_photos(
    photos: list[dict],
    quality_category: str | None = None,
    quality_status: str | None = None,
    min_quality: float | None = None,
    max_quality: float | None = None,
    selected_only: bool = False,
    similar_only: bool = False,
) -> list[dict]:
    result = []

    for photo in photos:
        if (
            quality_category is not None
            and photo["quality_category"] != quality_category
        ):
            continue

        if (
            quality_status is not None
            and photo["quality_status"] != quality_status
        ):
            continue

        score = photo["quality_score"]

        if min_quality is not None:
            if score is None or score < min_quality:
                continue

        if max_quality is not None:
            if score is None or score > max_quality:
                continue

        if selected_only and not photo["selected"]:
            continue

        if similar_only and photo["has_similar"] is not True:
            continue

        result.append(photo)

    return result


def sort_photos(
    photos: list[dict],
    sort_by: str = "name",
    descending: bool = False,
) -> list[dict]:
    if sort_by == "name":
        return sorted(
            photos,
            key=lambda photo: Path(photo["path"]).name.casefold(),
            reverse=descending,
        )

    if sort_by == "date":
        key_name = "date_taken"
    elif sort_by == "quality":
        key_name = "quality_score"
    else:
        raise ValueError(f"Неизвестный тип сортировки: {sort_by}")

    with_value = [
        photo for photo in photos
        if photo[key_name] is not None
    ]

    without_value = [
        photo for photo in photos
        if photo[key_name] is None
    ]

    with_value = sorted(
        with_value,
        key=lambda photo: photo[key_name],
        reverse=descending,
    )

    return with_value + without_value