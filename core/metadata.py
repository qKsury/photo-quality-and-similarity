from pathlib import Path
from PIL import Image, ExifTags


def get_metadata(path: Path) -> dict:
    img_path = Path(path)
    with Image.open(img_path) as img:
        exif_data = img.getexif()
        exif_ifd = exif_data.get_ifd(ExifTags.IFD.Exif)
        date_taken = exif_ifd.get(36867)
        exposure = exif_ifd.get(33434)
        f_number = exif_ifd.get(33437)
        iso = exif_ifd.get(34855)

        if f_number is not None:
            f_number = float(f_number)

        if exposure is not None:
            exposure = f"{exposure.numerator}/{exposure.denominator}"


        return {
            'date_taken': date_taken,
            'exposure_time': exposure,
            'f_number': f_number,
            'iso': iso
        }




