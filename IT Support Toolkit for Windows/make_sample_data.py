r"""
Fill C:\Data with made-up office files for testing the backup command.

  py make_sample_data.py
  py make_sample_data.py --folder C:\SomewhereElse

All names and figures are invented. Existing files are never overwritten.
"""

import argparse
import csv
import io
import random
from datetime import date, datetime, timedelta
from pathlib import Path

CLIENTS = [f"Sample Client {letter} Pte Ltd" for letter in "ABCDEFGH"]
STAFF = [f"Test User {n:02d}" for n in range(1, 13)]
DEPARTMENTS = ["Finance", "Payroll", "Tax", "Admin", "IT"]


def to_csv(header, rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return out.getvalue()


def build_files():
    """Return {relative path: file text}."""
    rng = random.Random(2026)  # fixed seed: the same data every time
    files = {}

    for month in range(1, 13):
        rows = []
        for n in range(1, 41):
            amount = round(rng.uniform(100, 5000), 2)
            gst = round(amount * 0.09, 2)
            rows.append([f"INV-2026{month:02d}-{n:03d}",
                         date(2026, month, rng.randint(1, 28)), rng.choice(CLIENTS),
                         f"{amount:.2f}", f"{gst:.2f}", f"{amount + gst:.2f}",
                         rng.choice(["Paid", "Paid", "Unpaid"])])
        files[f"Finance/Invoices/invoices_2026-{month:02d}.csv"] = to_csv(
            ["invoice_no", "date", "client", "amount", "gst", "total", "status"], rows)

    files["Admin/staff_list.csv"] = to_csv(
        ["staff_id", "name", "department", "email"],
        [[f"S{n:03d}", name, rng.choice(DEPARTMENTS), f"user{n:02d}@example.com"]
         for n, name in enumerate(STAFF, 1)])

    files["IT/equipment.csv"] = to_csv(
        ["asset_tag", "type", "assigned_to", "purchased"],
        [[f"TEST-{n:03d}", rng.choice(["Laptop", "Desktop", "Monitor", "Printer"]),
          rng.choice(STAFF), date(2023, 1, 1) + timedelta(days=rng.randint(0, 1000))]
         for n in range(1, 26)])

    for client in CLIENTS:
        files[f"Clients/{client}/notes.txt"] = (
            f"Client: {client}\nContact: {rng.choice(STAFF)}\n"
            "Note: sample file for backup testing. Not a real client.\n")

    when, lines = datetime(2026, 12, 1, 8, 30), []
    for _ in range(500):
        when += timedelta(minutes=rng.randint(1, 60))
        level = rng.choice(["INFO"] * 8 + ["WARNING", "ERROR"])
        lines.append(f"{when:%Y-%m-%d %H:%M} {level} Sample log entry")
    files["IT/Logs/system.log"] = "\n".join(lines) + "\n"
    return files


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--folder", default=r"C:\Data")
    root = Path(parser.parse_args().folder)

    created = skipped = 0
    try:
        for name, text in build_files().items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                with open(path, "x", encoding="utf-8") as f:  # x = never overwrite
                    f.write(text)
                created += 1
            except FileExistsError:
                skipped += 1
    except OSError as err:
        raise SystemExit(f"Error: {err}")
    print(f"{root}: created {created} file(s), skipped {skipped} that already existed")


if __name__ == "__main__":
    main()
