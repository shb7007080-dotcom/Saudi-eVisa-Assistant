from PIL import Image, ImageOps
from pathlib import Path
import pytesseract
from pytesseract import Output


def find_mrz_position(image):
    rotations = [0, 90, 180, 270]

    for angle in rotations:
        rotated = image.rotate(angle, expand=True) if angle else image

        data = pytesseract.image_to_data(
            rotated,
            output_type=Output.DICT,
            config="--psm 6"
        )

        words = []

        for i, raw in enumerate(data["text"]):
            word = "".join(
                c for c in raw.upper()
                if c.isalnum() or c == "<"
            )

            if not word:
                continue

            words.append({
                "text": word,
                "x": data["left"][i],
                "y": data["top"][i],
                "w": data["width"][i],
                "h": data["height"][i]
            })

        first_lines = [
            w for w in words
            if w["text"].startswith("P<")
            and "UZB" in w["text"]
        ]

        second_lines = [
            w for w in words
            if w["text"].startswith(("FA", "FB"))
            and "UZB" in w["text"]
            and len(w["text"]) >= 30
        ]

        for first in first_lines:
            for second in second_lines:
                if second["y"] <= first["y"]:
                    continue

                if abs(second["x"] - first["x"]) > 250:
                    continue

                char_height = max(
                    first["h"],
                    second["h"]
                )

                x1 = first["x"] + int(char_height * 1.3)
                x2 = first["x"] + int(char_height * 10.0)

                y1 = first["y"] - int(char_height * 13.1)
                y2 = first["y"] - int(char_height * 2.0)

                x1 = max(0, x1)
                y1 = max(0, y1)
                x2 = min(rotated.width, x2)
                y2 = min(rotated.height, y2)

                if x2 - x1 < 100 or y2 - y1 < 100:
                    continue

                return rotated, (x1, y1, x2, y2), angle

    raise ValueError(
        "MRZ joylashuvi aniqlanmadi. "
        "Rasmni qo'lda tekshirish kerak."
    )


def extract_portrait(image_path, output_path, crop_box=None):
    image = Image.open(image_path)
    image = ImageOps.exif_transpose(image).convert("RGB")

    if crop_box is None:
        image, crop_box, angle = find_mrz_position(image)
    else:
        angle = 0

    portrait = image.crop(crop_box)

    if portrait.width < 100 or portrait.height < 100:
        raise ValueError("Portret hududi juda kichik")

    Path(output_path).parent.mkdir(
        parents=True,
        exist_ok=True
    )

    portrait.save(
        output_path,
        format="JPEG",
        quality=95
    )

    return {
        "success": True,
        "path": str(output_path),
        "width": portrait.width,
        "height": portrait.height,
        "rotation": angle,
        "crop_box": crop_box
    }
