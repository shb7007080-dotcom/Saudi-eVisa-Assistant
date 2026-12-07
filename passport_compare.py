from datetime import datetime


FIELDS = (
    "first_name",
    "last_name",
    "father_name",
    "date_of_birth",
    "issue_date",
    "expiry_date",
    "gender",
)


def normalize_name(value):
    if not value:
        return None
    return "".join(
        char for char in str(value).upper()
        if char.isalpha()
    )


def normalize_date(value, field=None):
    if not value:
        return None

    digits = "".join(
        char for char in str(value)
        if char.isdigit()
    )

    try:
        if len(digits) == 6:
            year = 2000 + int(digits[:2])
            month = int(digits[2:4])
            day = int(digits[4:6])

            current_year = datetime.now().year

            if field == "date_of_birth" and year > current_year:
                year -= 100
            elif field == "expiry_date" and year < current_year:
                year += 100

            date = datetime(year, month, day)

        elif len(digits) == 8:
            date = None

            for pattern in ("%d%m%Y", "%Y%m%d"):
                try:
                    date = datetime.strptime(digits, pattern)
                    break
                except ValueError:
                    pass

            if date is None:
                return None
        else:
            return None

        return date.strftime("%d.%m.%Y")

    except ValueError:
        return None


def compare_values(visual, mrz, field):
    if field in ("first_name", "last_name", "father_name"):
        visual = normalize_name(visual)
        mrz = normalize_name(mrz)

    elif field in ("date_of_birth", "expiry_date"):
        visual = normalize_date(visual, field)
        mrz = normalize_date(mrz, field)

    elif field == "gender":
        visual = str(visual).upper() if visual else None
        mrz = str(mrz).upper() if mrz else None

    if not visual or not mrz:
        return "manual_review"

    return "match" if visual == mrz else "mismatch"


def compare_passport(visual_data, mrz_data):
    results = {}

    for field in FIELDS:
        visual = visual_data.get(field)
        mrz = mrz_data.get(field)

        if field == "issue_date":
            results[field] = {
                "visual": visual,
                "mrz": None,
                "status": "visual_review_required",
            }
            continue

        results[field] = {
            "visual": visual,
            "mrz": mrz,
            "status": compare_values(visual, mrz, field),
        }

    return {
        "fields": results,
        "review_required": True,
    }
