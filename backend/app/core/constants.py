"""Doimiy qiymatlar."""

from __future__ import annotations

GRADES: tuple[int, ...] = (5, 6, 7, 8, 9, 10, 11)
LETTERS: tuple[str, ...] = ("A", "B", "C")

DAYS_UZ: dict[int, str] = {
    1: "Dushanba",
    2: "Seshanba",
    3: "Chorshanba",
    4: "Payshanba",
    5: "Juma",
    6: "Shanba",
}

DAY_ALIASES: dict[str, int] = {
    "dushanba": 1, "dush": 1, "dsh": 1, "mon": 1, "monday": 1, "1": 1,
    "seshanba": 2, "sesh": 2, "tue": 2, "tuesday": 2, "2": 2,
    "chorshanba": 3, "chor": 3, "wed": 3, "wednesday": 3, "3": 3,
    "payshanba": 4, "pay": 4, "thu": 4, "thursday": 4, "4": 4,
    "juma": 5, "jum": 5, "fri": 5, "friday": 5, "5": 5,
    "shanba": 6, "shan": 6, "sat": 6, "saturday": 6, "6": 6,
    "yakshanba": 7, "yak": 7, "sun": 7, "sunday": 7, "7": 7,
}

REMINDER_OFFSETS: tuple[int, ...] = (5, 10, 15)


def normalize_class_name(grade: int | str, letter: str) -> str:
    return f"{int(grade)}-{str(letter).strip().upper()}"


def parse_class_name(name: str) -> tuple[int, str] | None:
    cleaned = "".join(str(name).split()).replace("—", "-").replace("–", "-")
    cleaned = cleaned.upper()
    if "-" not in cleaned:
        return None
    grade, letter = cleaned.rsplit("-", 1)
    if not grade.isdigit() or letter not in LETTERS:
        return None
    return int(grade), letter
