import json
from pathlib import Path

PROFILE_FILE = (
    Path(__file__).parent.parent
    / "database"
    / "profile.json"
)


def load_profile():
    if not PROFILE_FILE.exists():
        return {}

    with open(PROFILE_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def save_profile(data):
    profile = load_profile()

    for section, values in data.items():
        if section not in profile:
            profile[section] = {}

        if isinstance(values, dict):
            for key, value in values.items():
                if value not in ("", None):
                    profile[section][key] = value

    PROFILE_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(PROFILE_FILE, "w", encoding="utf-8") as file:
        json.dump(
            profile,
            file,
            ensure_ascii=False,
            indent=4
        )


def update_passport(data):
    save_profile({
        "personal_information": {
            "first_name": data.get("first_name", ""),
            "last_name": data.get("last_name", ""),
            "father_name": data.get("father_name", ""),
            "gender": data.get("gender", ""),
            "date_of_birth": data.get("date_of_birth", "")
        },
        "passport": {
            "issue_date": data.get("issue_date", ""),
            "expiry_date": data.get("expiry_date", "")
        }
    })
