"""Excel import uchun namuna fayl yaratish.

    python -m imports.make_sample
"""

from __future__ import annotations

from pathlib import Path

from backend.app.services.exports import sample_workbook

OUTPUT = Path(__file__).with_name("namuna.xlsx")


def main() -> None:
    OUTPUT.write_bytes(sample_workbook())
    print(f"Namuna yaratildi: {OUTPUT}")


if __name__ == "__main__":
    main()
