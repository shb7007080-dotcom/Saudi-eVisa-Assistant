import re


WEIGHTS = (7, 3, 1)


def char_value(char):
    if char == "<":
        return 0
    if "0" <= char <= "9":
        return int(char)
    if "A" <= char <= "Z":
        return ord(char) - ord("A") + 10
    raise ValueError("MRZ belgisi noto'g'ri")


def check_digit(value):
    total = sum(
        char_value(char) * WEIGHTS[i % 3]
        for i, char in enumerate(value)
    )
    return str(total % 10)


def validate_mrz(line1, line2):
    if not isinstance(line1, str) or not isinstance(line2, str):
        return False

    line1 = line1.upper()
    line2 = line2.upper()

    if len(line1) != 44 or len(line2) != 44:
        return False

    if not re.fullmatch(r"P<[A-Z]{3}[A-Z<]+", line1):
        return False

    if line1[2:5] != "UZB":
        return False

    if line2[10:13] != "UZB":
        return False

    if not re.fullmatch(r"[A-Z0-9<]{9}", line2[0:9]):
        return False

    if not line2[13:19].isdigit():
        return False

    if line2[20] not in ("M", "F", "<"):
        return False

    if not line2[21:27].isdigit():
        return False

    if check_digit(line2[0:9]) != line2[9]:
        return False

    if check_digit(line2[13:19]) != line2[19]:
        return False

    if check_digit(line2[21:27]) != line2[27]:
        return False

    composite = (
        line2[0:10] +
        line2[13:20] +
        line2[21:43]
    )

    if check_digit(composite) != line2[43]:
        return False

    return True


def parse_mrz(line1, line2):
    line1 = line1.upper()
    line2 = line2.upper()

    if not validate_mrz(line1, line2):
        raise ValueError("MRZ tekshiruvdan o'tmadi")

    name_field = line1[5:44]

    if "<<" not in name_field:
        raise ValueError("Familiya va ism ajratilmadi")

    surname_raw, given_raw = name_field.split("<<", 1)

    surname = surname_raw.replace("<", " ").strip()
    given_parts = given_raw.rstrip("<").split("<")

    first_name = given_parts[0].strip() if given_parts else ""
    father_name = given_parts[1].strip() if len(given_parts) > 1 else ""

    if not surname or not first_name:
        raise ValueError("Familiya yoki ism topilmadi")

    if not surname.isalpha() or not first_name.isalpha():
        raise ValueError("Familiya yoki ism shubhali")

    if father_name and not father_name.isalpha():
        raise ValueError("Otasining ismi shubhali: qo'lda tekshiring")

    return {
        "last_name": surname,
        "first_name": first_name,
        "father_name": father_name,
        "date_of_birth": line2[13:19],
        "gender": line2[20],
        "expiry_date": line2[21:27],
        "verified": False,
        "review_required": True
    }
