# MAC Address Vendor Lookup Tool

A command-line utility that identifies the manufacturer of network devices
from their MAC addresses, classifies devices by likely type, supports bulk
lookups, and exports results to CSV or PDF.

## Features

- **Vendor lookup** — resolves any MAC address to its registered vendor
  using the IEEE OUI (Organizationally Unique Identifier) registry,
  bundled offline via the `manuf` library. No internet connection or
  API key needed.
- **Device classification** — a keyword-based heuristic buckets each
  vendor into a device category (Mobile / Personal Device, Networking
  Equipment, IoT / Embedded Device, Computer / Workstation, Virtual
  Machine, Printer / Peripheral, Audio / Smart Home, or Other).
- **Locally administered / randomized MAC detection** — flags
  privacy-randomized addresses (common on modern phones/laptops) instead
  of guessing a vendor for them, since those addresses aren't factory
  assigned.
- **Bulk lookup** — process a plain text file (one MAC per line) or a
  CSV file (looks for a `mac` column, or falls back to the first column).
- **Export** — write results to CSV and/or a formatted PDF report with
  a category summary table.

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Usage

```bash
# Single MAC address
python3 mac_lookup.py -m 3C:5A:B4:12:34:56

# Bulk lookup from a text file (one MAC per line, '#' comments allowed)
python3 mac_lookup.py -f macs.txt

# Bulk lookup from a CSV file
python3 mac_lookup.py -f macs.csv

# Export to CSV and/or PDF
python3 mac_lookup.py -f macs.txt --csv results.csv --pdf results.pdf

# Read MACs from stdin
cat macs.txt | python3 mac_lookup.py -f -

# Suppress the console table (useful when only exporting)
python3 mac_lookup.py -f macs.txt --pdf results.pdf --quiet
```

MAC addresses can be given in any common format: `AA:BB:CC:DD:EE:FF`,
`AA-BB-CC-DD-EE-FF`, `AABB.CCDD.EEFF`, or bare `AABBCCDDEEFF`.

## How classification works

Each resolved vendor's full registered name is matched (case-insensitively)
against keyword lists per category in `CLASSIFICATION_RULES` inside
`mac_lookup.py`. This is intentionally simple and transparent — extend the
lists there to add more vendors or categories.

## Testing

Tested end-to-end on Kali Linux:

| Step | Command | Result |
|------|---------|--------|
| 1 | `ls` | Confirmed project files present: `mac_lookup.py`, `README.md`, `requirements.txt`, `sample_macs.txt` |
| 2 | `python3 -m venv venv` | Isolated Python virtual environment created |
| 3 | `source venv/bin/activate` + `pip install -r requirements.txt` | `manuf` and `reportlab` installed cleanly inside the venv |
| 4 | `python3 mac_lookup.py -m 3C:5A:B4:12:34:56` | Single MAC correctly resolved to Google / Mobile / Personal Device |
| 4 | `python3 mac_lookup.py -f sample_macs.txt` | Bulk lookup — 8/9 addresses resolved successfully |
| 5 | `python3 mac_lookup.py -f sample_macs.txt --csv results.csv --pdf results.pdf` | `results.csv` and `results.pdf` generated successfully |
| 6 | `python3 mac_lookup.py -f live_macs.txt` | Real MACs captured from the local network's ARP table (`arp -a`) — 2/2 resolved, correctly flagged as randomized/private |

Edge cases confirmed working:
- Documentation/private OUI ranges (e.g. `AC:DE:48:...`) labeled `Private`.
- Locally administered / randomized MACs (e.g. `02:00:00:...`, and both live-captured
  MACs `52:55:0A:00:02:02` / `52:55:0A:00:02:03`) flagged as `Randomized / Private`
  instead of a false vendor.
- Invalid input (e.g. `not-a-mac-address`) reported as an error, not a crash.

## Project structure

```
mac-vendor-lookup-tool/
├── mac_lookup.py       # main tool (CLI, lookup, classification, export)
├── requirements.txt    # Python dependencies
├── sample_macs.txt     # example input for testing
└── README.md
```

## Possible extensions

- Add a `--json` export option.
- Add a simple web UI (e.g. Flask) around the same `MacVendorLookup` class.
- Extend `CLASSIFICATION_RULES` with more vendors, or load them from a
  config file.
- Cross-reference results with live network scan data (e.g. `arp -a` or
  `nmap`) to build an automatic device inventory.
