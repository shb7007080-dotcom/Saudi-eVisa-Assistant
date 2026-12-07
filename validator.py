def validate_passport(data):
    errors = []

    required = [
        "first_name",
        "last_name",
        "passport_number",
        "nationality",
        "date_of_birth",
        "gender",
        "expiry_date"
    ]

    for field in required:
        if not data.get(field):
            errors.append(f"{field} aniqlanmadi")

    if data.get("gender") not in ["M", "F"]:
        errors.append("Jins ma'lumoti noto'g'ri")

    number = data.get("passport_number", "")

    if not (6 <= len(number) <= 9):
        errors.append("Pasport raqami tekshirilishi kerak")

    if errors:
        return False, errors

    return True, []
