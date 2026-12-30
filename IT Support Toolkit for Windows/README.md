# IT Support Toolkit for Windows

A small Python command-line tool for everyday IT support work: checking a PC's health, keeping an equipment list, backing up folders and sorting helpdesk tickets.

It uses only the Python standard library, so there are no packages to install.

## Features

| Command | What it does |
|---|---|
| `health` | Checks free disk space, DNS and connections to servers you choose |
| `inventory` | Adds or updates the current PC in a CSV equipment list |
| `backup` | Zips a folder, verifies every file with SHA-256, then removes old backups |
| `triage` | Gives each helpdesk ticket a category and priority, based on keywords |

## Requirements

- Windows with PowerShell
- Python 3.9 or later

## Quick start

Download or clone this repository, open a Command Prompt in its folder and run:

```bat
py make_sample_data.py
py it_support_toolkit.py backup --source C:\Data --dest C:\Backups --keep 7
py it_support_toolkit.py triage --input sample_tickets.csv --output triaged.csv
```

The first command fills `C:\Data` with made-up office files for testing. It never overwrites existing files.

## Usage

### Health check

```bat
py it_support_toolkit.py health --min-free 15 --host fileserver:445
```

Repeat `--host` to test more servers. The exit code is `0` if every check passes and `1` if any fails, so it can be used with Task Scheduler or a monitoring tool.

### Equipment inventory

```bat
py it_support_toolkit.py inventory --file assets.csv --owner "Finance"
```

Records the hostname, owner, Windows version, model, serial number, RAM, disk size, IP address and time last seen. Running it again on the same PC updates its row instead of adding another.

### Backup

```bat
py it_support_toolkit.py backup --source C:\Data --dest D:\Backups --keep 7
```

> **Warning:** `--keep 7` keeps the newest 7 backups of that folder and permanently deletes older ones made by this tool.

Old backups are deleted only after the new one is complete and verified. For real data, save backups to a different drive.

To restore, extract the ZIP file in File Explorer.

### Ticket triage

```bat
py it_support_toolkit.py triage --input sample_tickets.csv --output triaged.csv
```

The input CSV needs a `description` column; `subject` is optional. If it also has an `expected_category` column, the tool reports how often its answer matches.

Example output:

```text
Triaged 8 ticket(s) -> triaged.csv
  Priority: High 3, Medium 3, Low 2
  Category: Network 2, Security 1, Software 1, Account 1, Printer 1, Hardware 1, Other 1
  Accuracy: 7/8 match expected_category (88%)
```

To change the keywords, edit `CATEGORIES`, `HIGH_WORDS` and `LOW_WORDS` in `it_support_toolkit.py`.

## Files

| File | Purpose |
|---|---|
| `it_support_toolkit.py` | The toolkit |
| `make_sample_data.py` | Creates sample files for testing backups |
| `sample_tickets.csv` | Eight made-up helpdesk tickets |

## Limitations

- Triage matches keywords, so it can miss tickets that are worded in an unexpected way.
- Backups are not encrypted, and files locked by another program are skipped and reported.
- Backups are full copies, not incremental.

## Privacy

The toolkit does not upload your files, tickets or inventory. The `health` command only makes a DNS lookup and connects to the servers you name.

All sample data created. Do not commit real tickets, equipment lists or backups to a public repository.
