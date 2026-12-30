#!/usr/bin/env python3
"""

import argparse
import csv
import hashlib
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import zipfile
from collections import Counter
from datetime import datetime
from pathlib import Path


def read_csv(path):
    # utf-8-sig copes with the invisible marker Excel puts at the file start
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        return list(reader), list(reader.fieldnames or [])


def safe_cell(value):
    """Stop Excel from running ticket text such as '=cmd...' as a formula."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@")) else text


def write_csv(path, rows, fields):
    """Write to a temporary file first, so a crash can't leave half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: safe_cell(row.get(k)) for k in fields})
    os.replace(tmp, path)


def parse_host(text):
    host, sep, port = text.rpartition(":")
    if not sep or not host or not port.isdigit() or not 0 < int(port) < 65536:
        raise argparse.ArgumentTypeError(f"'{text}' should look like server:443")
    return host, int(port)


def cmd_health(args):
    results = []

    usage = shutil.disk_usage(args.path)
    free_pct = usage.free / usage.total * 100
    results.append((free_pct >= args.min_free, f"Disk {args.path}",
                    f"{free_pct:.1f}% free ({usage.free / 1024**3:.1f} GB)"))

    try:
        results.append((True, "DNS lookup",
                        f"{args.dns} -> {socket.gethostbyname(args.dns)}"))
    except OSError as err:
        results.append((False, "DNS lookup", f"{args.dns}: {err}"))

    for host, port in args.host:
        start = datetime.now()
        try:
            with socket.create_connection((host, port), timeout=args.timeout):
                ms = (datetime.now() - start).total_seconds() * 1000
            results.append((True, f"Connect {host}:{port}", f"{ms:.0f} ms"))
        except OSError as err:
            results.append((False, f"Connect {host}:{port}", str(err)))

    print(f"Health check: {socket.gethostname()}  {datetime.now():%Y-%m-%d %H:%M}")
    for ok, name, detail in results:
        print(f"  [{'OK' if ok else 'FAIL'}] {name}: {detail}")

    # Exit code 1 lets Task Scheduler or a monitoring tool raise an alert
    return 0 if all(ok for ok, _, _ in results) else 1


INVENTORY_FIELDS = ["hostname", "owner", "os", "model", "serial", "ram_gb",
                    "disk_gb", "ip_address", "last_seen"]


def hardware_details():
    """Return model, serial and RAM. Anything unavailable is left blank."""
    info = {"model": "", "serial": "", "ram_gb": ""}
    script = (
        "$c = Get-CimInstance Win32_ComputerSystem;"
        "$b = Get-CimInstance Win32_BIOS;"
        "@{model=$c.Model; serial=$b.SerialNumber;"
        "ram_gb=[math]::Round($c.TotalPhysicalMemory/1GB)} | ConvertTo-Json"
    )
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", script],
                             capture_output=True, text=True, timeout=30, check=True)
        info.update(json.loads(out.stdout))
    except (OSError, subprocess.SubprocessError, ValueError) as err:
        print(f"Warning: could not read hardware details: {err}", file=sys.stderr)
    return info


def local_ip():
    """Find the address used for outgoing traffic. No data is actually sent."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 80))
            return s.getsockname()[0]
        except OSError:
            return ""


def cmd_inventory(args):
    rows, fields = read_csv(args.file) if Path(args.file).exists() else ([], [])
    # Keep any extra columns that colleagues have added to the register
    fields += [f for f in INVENTORY_FIELDS if f not in fields]

    hostname = socket.gethostname()
    record = {
        "hostname": hostname,
        "os": f"{platform.system()} {platform.release()}",
        "disk_gb": round(shutil.disk_usage(Path.home().anchor).total / 1024**3),
        "ip_address": local_ip(),
        "last_seen": f"{datetime.now():%Y-%m-%d %H:%M}",
        **hardware_details(),
    }
    if args.owner:
        record["owner"] = args.owner

    existing = next((r for r in rows
                     if (r.get("hostname") or "").lower() == hostname.lower()), None)
    if existing:
        # Don't blank out a value someone typed in by hand
        existing.update({k: v for k, v in record.items() if v not in ("", None)})
    else:
        rows.append(record)

    write_csv(args.file, rows, fields)
    print(f"{'Updated' if existing else 'Added'} {hostname} in {args.file} "
          f"({len(rows)} device(s) in total)")
    return 0


def sha256(stream):
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(chunk)
    return digest.hexdigest()


def cmd_backup(args):
    source, dest = Path(args.source).resolve(), Path(args.dest).resolve()
    if not source.is_dir():
        raise SystemExit(f"Source folder not found: {source}")
    if dest == source or source in dest.parents:
        raise SystemExit("The destination must be outside the source folder.")
    dest.mkdir(parents=True, exist_ok=True)

    prefix = re.sub(r"[^\w-]", "_", source.name) or "backup"
    final = dest / f"{prefix}_{datetime.now():%Y%m%d-%H%M%S}.zip"
    partial = final.with_suffix(".partial")
    hashes, skipped = {}, []

    with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED,
                         strict_timestamps=False) as archive:
        for path in sorted(source.rglob("*")):
            if path.is_symlink() or not path.is_file():
                continue
            name = path.relative_to(source).as_posix()
            try:
                with open(path, "rb") as f:
                    expected = sha256(f)
                archive.write(path, name)
                hashes[name] = expected
            except OSError as err:  # for example, a file locked by another app
                skipped.append(f"{name}: {err}")

    # An unverified backup is not a backup: read every file back out
    with zipfile.ZipFile(partial) as archive:
        bad = []
        for name, expected in hashes.items():
            try:
                with archive.open(name) as f:
                    if sha256(f) != expected:
                        bad.append(name)
            except (zipfile.BadZipFile, KeyError):
                bad.append(name)

    if bad or not hashes:
        partial.unlink()
        reason = f"{len(bad)} file(s) did not match" if bad else "no files were copied"
        print(f"BACKUP FAILED: {reason}. Old backups were kept.", file=sys.stderr)
        for line in bad + skipped:
            print(f"  {line}", file=sys.stderr)
        return 1

    os.replace(partial, final)
    print(f"Backup verified: {final} ({len(hashes)} files, "
          f"{final.stat().st_size / 1024**2:.2f} MB)")

    if skipped:
        print(f"WARNING: {len(skipped)} file(s) skipped. Old backups were kept.",
              file=sys.stderr)
        for line in skipped:
            print(f"  {line}", file=sys.stderr)
        return 1

    pattern = re.compile(rf"{re.escape(prefix)}_\d{{8}}-\d{{6}}\.zip")
    ours = sorted(p for p in dest.iterdir() if pattern.fullmatch(p.name))
    for old in ours[:-args.keep]:
        old.unlink()
        print(f"Removed old backup: {old.name}")
    return 0


CATEGORIES = {
    "Security": ["phishing", "virus", "malware", "suspicious", "hacked", "ransomware"],
    "Account": ["password", "login", "log in", "locked out", "mfa", "access denied"],
    "Network": ["wifi", "wi-fi", "internet", "vpn", "network", "disconnect"],
    "Printer": ["printer", "printing", "toner", "paper jam", "scanner"],
    "Hardware": ["laptop", "monitor", "keyboard", "mouse", "battery", "screen"],
    "Software": ["excel", "outlook", "teams", "install", "software", "crash", "update"],
}
PRIORITIES = ["High", "Medium", "Low"]
HIGH_WORDS = ["urgent", "everyone", "whole office", "all users", "server down",
              "cannot work", "can't work", "deadline today"]
LOW_WORDS = ["when free", "no rush", "not urgent", "request for", "would like"]

def has_word(text, words):
    return any(re.search(rf"\b{re.escape(w)}", text) for w in words)


def triage_ticket(text):
    text = text.lower()
    category = next((c for c, words in CATEGORIES.items() if has_word(text, words)),
                    "Other")
    if category == "Security":
        priority = "High"
    elif has_word(text, LOW_WORDS):  # first, so "not urgent" isn't read as "urgent"
        priority = "Low"
    elif has_word(text, HIGH_WORDS):
        priority = "High"
    else:
        priority = "Medium"
    return category, priority


def cmd_triage(args):
    if Path(args.input).resolve() == Path(args.output).resolve():
        raise SystemExit("Choose an output file that is different from the input.")

    rows, fields = read_csv(args.input)
    if "description" not in fields:
        raise SystemExit("The input CSV needs a 'description' column.")

    for row in rows:
        text = f"{row.get('subject') or ''} {row['description'] or ''}"
        category, priority = triage_ticket(text)
        row.update(category=category, priority=priority)

    rows.sort(key=lambda r: PRIORITIES.index(r["priority"]))
    fields += [f for f in ("category", "priority") if f not in fields]
    write_csv(args.output, rows, fields)

    print(f"Triaged {len(rows)} ticket(s) -> {args.output}")
    for label in ("priority", "category"):
        counts = Counter(r[label] for r in rows).most_common()
        print(f"  {label.title()}: " + ", ".join(f"{k} {n}" for k, n in counts))

    # If a person has labelled the tickets, measure how often the tool agrees
    labelled = [r for r in rows if r.get("expected_category")]
    if labelled:
        right = sum(r["category"] == r["expected_category"] for r in labelled)
        print(f"  Accuracy: {right}/{len(labelled)} match expected_category "
              f"({right / len(labelled):.0%})")
    return 0


def positive_int(text):
    if not text.isdigit() or int(text) < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return int(text)


def main():
    if platform.system() != "Windows":
        raise SystemExit("This toolkit is for Windows only.")

    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("health", help="check disk, DNS and network")
    p.add_argument("--path", default=Path.home().anchor, help="drive to check")
    p.add_argument("--min-free", type=float, default=15, help="minimum %% free")
    p.add_argument("--dns", default="www.microsoft.com", help="name to look up")
    p.add_argument("--host", type=parse_host, action="append", default=[],
                   help="server:port to test; repeat for more")
    p.add_argument("--timeout", type=float, default=3)
    p.set_defaults(func=cmd_health)

    p = sub.add_parser("inventory", help="record this computer in a CSV")
    p.add_argument("--file", required=True)
    p.add_argument("--owner", default="")
    p.set_defaults(func=cmd_inventory)

    p = sub.add_parser("backup", help="zip and verify a folder")
    p.add_argument("--source", required=True)
    p.add_argument("--dest", required=True)
    p.add_argument("--keep", type=positive_int, default=7, help="backups to keep")
    p.set_defaults(func=cmd_backup)

    p = sub.add_parser("triage", help="categorise helpdesk tickets")
    p.add_argument("--input", required=True)
    p.add_argument("--output", required=True)
    p.set_defaults(func=cmd_triage)

    args = parser.parse_args()
    try:
        return args.func(args)
    except OSError as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
