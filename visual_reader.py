import re
from datetime import datetime
from collections import Counter

import pytesseract
from PIL import Image, ImageOps, ImageEnhance
from pytesseract import Output


FIELDS = {
    "last_name": ["FAMILIYASI", "SURNAME"],
    "first_name": ["ISMI", "GIVEN"],
    "father_name": ["OTASINING", "FATHER"],
    "date_of_birth": ["TUG'ILGAN", "BIRTH"],
    "gender": ["JINSI", "SEX"],
    "issue_date": ["BERILGAN", "ISSUE"],
    "expiry_date": ["AMAL", "EXPIRY"],
}


def prepare_image(image_path):
    image = Image.open(image_path)
    return ImageOps.exif_transpose(image).convert("L")


def normalize_visual_date(value):
    digits = re.sub(r"[^0-9]", "", value)

    if len(digits) != 8:
        return None

    try:
        return datetime.strptime(
            digits, "%d%m%Y"
        ).strftime("%d.%m.%Y")
    except ValueError:
        return None


def clean_visual_name(value):
    value = re.sub(r"[^A-Z< ]", "", value.upper())
    value = value.replace("<", " ")
    value = re.sub(r"\s+", " ", value).strip()

    return value if len(value) >= 2 else None


def get_words(image):
    data = pytesseract.image_to_data(
        image,
        config="--psm 11",
        output_type=Output.DICT
    )

    words = []

    for i, raw in enumerate(data["text"]):
        word = raw.strip().upper()

        try:
            confidence = float(data["conf"][i])
        except (ValueError, TypeError):
            continue

        if not word or confidence < 0:
            continue

        words.append({
            "text": word,
            "x": data["left"][i],
            "y": data["top"][i],
            "w": data["width"][i],
            "h": data["height"][i],
        })

    return words


def find_label(words, labels, after_y=0):
    candidates = [
        word for word in words
        if word["y"] >= after_y
        and any(label in word["text"] for label in labels)
    ]

    if not candidates:
        return None

    first_y = min(word["y"] for word in candidates)

    same_row = [
        word for word in candidates
        if word["y"] <= first_y + 8
    ]

    return min(same_row, key=lambda item: item["x"])


def read_value_area(image, anchor, field):
    x1 = max(0, anchor["x"] - 30)
    x2 = min(image.width, x1 + 500)

    y1 = anchor["y"] + anchor["h"] + 5
    y2 = min(image.height, y1 + 65)

    crop = image.crop((x1, y1, x2, y2))
    crop = ImageOps.autocontrast(crop)
    crop = ImageEnhance.Contrast(crop).enhance(1.8)
    crop = crop.resize(
        (crop.width * 3, crop.height * 3),
        Image.Resampling.LANCZOS
    )

    if field in ("date_of_birth", "issue_date", "expiry_date"):
        base = "-c tessedit_char_whitelist=0123456789./- "
    elif field == "gender":
        base = "-c tessedit_char_whitelist=MF"
    else:
        base = ""

    readings = []

    for psm in (7, 6, 11):
        config = f"--psm {psm} {base}".strip()
        reading = pytesseract.image_to_string(
            crop,
            config=config
        ).strip()
        readings.append(reading)

    return readings


def find_page_dates(image):
    data = pytesseract.image_to_data(
        image,
        config="--psm 6",
        output_type=Output.DICT
    )

    tokens = []

    for i, raw in enumerate(data["text"]):
        digits = re.sub(r"[^0-9]", "", raw)

        if not digits or len(digits) > 4:
            continue

        try:
            confidence = float(data["conf"][i])
        except (ValueError, TypeError):
            continue

        if confidence < 40:
            continue

        tokens.append({
            "digits": digits,
            "x": data["left"][i],
            "y": data["top"][i],
        })

    rows = []

    for token in sorted(tokens, key=lambda item: item["y"]):
        row = next(
            (r for r in rows if abs(r["y"] - token["y"]) <= 15),
            None
        )

        if row is None:
            rows.append({"y": token["y"], "tokens": [token]})
        else:
            row["tokens"].append(token)
            row["y"] = sum(t["y"] for t in row["tokens"]) // len(row["tokens"])

    candidates = []

    for row in rows:
        items = sorted(row["tokens"], key=lambda item: item["x"])

        for i in range(len(items) - 2):
            a, b, c = items[i:i + 3]

            if not (len(a["digits"]) <= 2 and len(b["digits"]) <= 2 and len(c["digits"]) == 4):
                continue

            normalized = normalize_visual_date(
                a["digits"] + b["digits"] + c["digits"]
            )

            if normalized and normalized not in [v["date"] for v in candidates]:
                candidates.append({"date": normalized, "y": row["y"]})

    return sorted(candidates, key=lambda item: item["y"])

def read_visual_passport(image_path):
    image = prepare_image(image_path)
    words = get_words(image)

    anchors = {}
    previous_y = 0

    for field, labels in FIELDS.items():
        anchor = find_label(words, labels, previous_y)

        if anchor:
            anchors[field] = anchor
            previous_y = anchor["y"]

    result = {}

    for field, anchor in anchors.items():
        readings = read_value_area(image, anchor, field)
        value = None

        if field in (
            "date_of_birth",
            "issue_date",
            "expiry_date"
        ):
            for reading in readings:
                value = normalize_visual_date(reading)
                if value:
                    break

        elif field == "gender":
            for reading in readings:
                match = re.search(r"\b([MF])\b", reading.upper())
                if match:
                    value = match.group(1)
                    break

        else:
            for reading in readings:
                value = clean_visual_name(reading)
                if value:
                    break

        result[field] = {
            "value": value,
            "status": "manual_review",
            "label_found": True,
            "ocr_readings": readings
        }

    dates = find_page_dates(image)

    date_fields = (
        "date_of_birth",
        "issue_date",
        "expiry_date"
    )

    for index, field in enumerate(date_fields):
        if index < len(dates):
            result[field] = {
                "value": dates[index]["date"],
                "status": "manual_review",
                "method": "whole_page_date_detection"
            }
        elif field not in result:
            result[field] = {
                "value": None,
                "status": "date_not_found"
            }

    for field in FIELDS:
        if field not in result:
            result[field] = {
                "value": None,
                "status": "label_not_found"
            }

    return {
        "fields": result,
        "review_required": True,
        "status": "Natijalar qo'lda tekshirilishi kerak"
    }
