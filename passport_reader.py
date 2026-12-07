import re
from collections import Counter

import pytesseract
from PIL import Image, ImageOps, ImageEnhance, ImageFilter

from automation.mrz_parser import validate_mrz


OCR_CONFIGS = (6, 7, 11)


def clean_line(text):
    text = text.upper().replace(" ", "")
    text = text.replace("«", "<").replace("‹", "<")
    return re.sub(r"[^A-Z0-9<]", "", text)


def prepare_variants(image):
    image = ImageOps.exif_transpose(image).convert("L")
    width, height = image.size

    crops = [
        image.crop((0, int(height * 0.80), width, height)),
        image.crop((0, int(height * 0.55), width, height)),
    ]

    variants = []

    for crop in crops:
        crop = crop.resize(
            (crop.width * 2, crop.height * 2),
            Image.Resampling.LANCZOS
        )
        crop = ImageOps.autocontrast(crop)
        crop = ImageEnhance.Contrast(crop).enhance(2.0)

        variants.append(crop)
        variants.append(crop.filter(ImageFilter.SHARPEN))

    return variants


def find_candidates(text):
    first = []
    second = []

    for raw in text.splitlines():
        line = clean_line(raw)

        for start in range(len(line) - 43):
            candidate = line[start:start + 44]

            if len(candidate) != 44:
                continue

            if candidate.startswith("P<UZB"):
                first.append(candidate)

            if candidate[10:13] == "UZB":
                second.append(candidate)

    return first, second


def read_ocr_candidates(image):
    first_votes = Counter()
    second_votes = Counter()

    for variant in prepare_variants(image):
        for psm in OCR_CONFIGS:
            text = pytesseract.image_to_string(
                variant,
                config=(
                    f"--psm {psm} "
                    "-c tessedit_char_whitelist="
                    "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789<"
                )
            )

            first, second = find_candidates(text)
            first_votes.update(first)
            second_votes.update(second)

    return first_votes, second_votes


def valid_second_lines(votes):
    dummy_line = "P<UZB" + "A" * 39

    return {
        line: count
        for line, count in votes.items()
        if validate_mrz(dummy_line, line)
    }


def choose_first_line(votes):
    groups = {}

    for line, count in votes.items():
        if len(line) != 44 or not line.startswith("P<UZB"):
            continue

        name_field = line[5:44]

        if "<<" not in name_field:
            continue

        surname, given = name_field.split("<<", 1)
        parts = given.split("<")

        first_name = parts[0] if parts else ""
        father_raw = parts[1] if len(parts) > 1 else ""

        if not surname.isalpha() or not first_name.isalpha():
            continue

        key = (surname, first_name)

        if key not in groups:
            groups[key] = Counter()

        groups[key]["total"] += count

        for position, char in enumerate(father_raw):
            if char.isalpha():
                groups[key][f"{position}:{char}"] += count

    if not groups:
        return None

    ranked = sorted(
        groups.items(),
        key=lambda item: item[1]["total"],
        reverse=True
    )

    if (
        len(ranked) > 1
        and ranked[0][1]["total"] == ranked[1][1]["total"]
    ):
        return None

    (surname, first_name), votes_for_name = ranked[0]
    total = votes_for_name["total"]

    father_name = ""

    for position in range(20):
        letters = {
            key.split(":")[1]: count
            for key, count in votes_for_name.items()
            if key.startswith(f"{position}:")
        }

        if not letters:
            break

        char, count = max(
            letters.items(),
            key=lambda item: item[1]
        )

        if count / total < 0.70:
            break

        father_name += char

    if not father_name:
        return None

    name_field = (
        surname + "<<" +
        first_name + "<" +
        father_name
    )

    if len(name_field) > 39:
        return None

    return "P<UZB" + name_field.ljust(39, "<")


def find_mrz(image):
    first_votes, second_votes = read_ocr_candidates(image)

    second_lines = valid_second_lines(second_votes)

    if not second_lines:
        return None

    ranked = sorted(
        second_lines.items(),
        key=lambda item: item[1],
        reverse=True
    )

    if (
        len(ranked) > 1
        and ranked[0][1] == ranked[1][1]
    ):
        return None

    line1 = choose_first_line(first_votes)

    if not line1:
        return None

    return line1, ranked[0][0]


def read_passport(image_path):
    with Image.open(image_path) as image:
        result = find_mrz(image)

    if not result:
        raise ValueError(
            "MRZ ishonchli aniqlanmadi. "
            "Qo'lda tekshirish kerak."
        )

    line1, line2 = result

    return {
        "mrz_line_1": line1,
        "mrz_line_2": line2,
        "status": "Ikkinchi MRZ qatori nazorat raqamlari bilan tekshirildi",
        "review_required": True
    }
