from pathlib import Path
from datetime import datetime, date
import re

from PIL import Image, ImageOps, ImageEnhance, ImageFilter
import pytesseract

from automation.passport_reader import read_passport
from automation.mrz_parser import parse_mrz
from automation.profile_manager import update_passport
from automation.portrait_extractor import extract_portrait
from automation.photo_processor import prepare_photo


def normalize_mrz_date(value, date_type):
    if not re.fullmatch(r"\d{6}", value):
        return ""

    yy = int(value[0:2])
    month = int(value[2:4])
    day = int(value[4:6])

    today = date.today()
    candidates = []

    for century in (1900, 2000):
        try:
            candidates.append(
                date(century + yy, month, day)
            )
        except ValueError:
            pass

    if not candidates:
        return ""

    if date_type == "birth":
        past_dates = [
            item for item in candidates
            if item <= today
        ]

        if not past_dates:
            return ""

        selected = max(past_dates)
    else:
        selected = min(
            candidates,
            key=lambda item: abs((item - today).days)
        )

    return selected.strftime("%d.%m.%Y")


def read_issue_date(image_path):
    image = ImageOps.exif_transpose(
        Image.open(image_path)
    )

    width, height = image.size

    crop = image.crop((
        int(width * 0.30),
        int(height * 0.79),
        int(width * 0.62),
        int(height * 0.85)
    ))

    crop = crop.convert("L")
    crop = crop.resize(
        (crop.width * 4, crop.height * 4),
        Image.Resampling.LANCZOS
    )

    crop = ImageEnhance.Contrast(crop).enhance(2)
    crop = crop.filter(ImageFilter.SHARPEN)

    text = pytesseract.image_to_string(
        crop,
        config="--psm 6"
    )

    match = re.search(
        r"(?<!\d)(\d{1,2})\s+(\d{1,2})\s+(\d{4})(?!\d)",
        text
    )

    if not match:
        return ""

    day, month, year = match.groups()

    try:
        result = datetime(
            int(year),
            int(month),
            int(day)
        )

        return result.strftime("%d.%m.%Y")
    except ValueError:
        return ""


def process_passport(image_path):
    image_path = Path(image_path)

    if not image_path.exists():
        raise FileNotFoundError(
            f"Pasport rasmi topilmadi: {image_path}"
        )

    print("1. Pasport o'qilmoqda...")

    mrz = read_passport(str(image_path))

    data = parse_mrz(
        mrz["mrz_line_1"],
        mrz["mrz_line_2"]
    )

    data["date_of_birth"] = normalize_mrz_date(
        data["date_of_birth"],
        "birth"
    )

    data["expiry_date"] = normalize_mrz_date(
        data["expiry_date"],
        "expiry"
    )

    data["issue_date"] = read_issue_date(image_path)

    print("2. Portret ajratilmoqda...")

    portrait_path = Path("photos/auto_portrait.jpg")
    final_photo_path = Path("photos/saudi_photo.jpg")

    portrait_result = extract_portrait(
        str(image_path),
        str(portrait_path)
    )

    print("Portret:", portrait_result["width"], "x", portrait_result["height"])

    print("3. Saudi eVisa surati tayyorlanmoqda...")

    with Image.open(portrait_path) as portrait:
        photo_result = prepare_photo(
            portrait,
            final_photo_path
        )

    print("\nNATIJA:")
    print("Ism:", data["first_name"])
    print("Familiya:", data["last_name"])
    print("Otasining ismi:", data["father_name"])
    print("Tug'ilgan sana:", data["date_of_birth"])
    print("Pasport berilgan sana:", data["issue_date"])
    print("Amal qilish muddati:", data["expiry_date"])
    print("Jinsi:", data["gender"])

    print("\nTAYYOR SURAT:")
    print("Fayl:", photo_result["path"])
    print("O'lcham:", photo_result["width"], "x", photo_result["height"])
    print("Hajm:", photo_result["size_kb"], "KB")

    print("\nHolat: QO'LLDA TEKSHIRISH KERAK")

    update_passport(data)

    return {
        "passport_data": data,
        "portrait": portrait_result,
        "photo": photo_result,
        "manual_review_required": True
    }


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print(
            "Foydalanish: "
            "python -m automation.passport_pipeline "
            "documents/buxoro1.jpg"
        )
    else:
        try:
            process_passport(sys.argv[1])
        except Exception as error:
            print("\nXATOLIK:", error)
