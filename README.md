# MAC Address Vendor Lookup Tool

A Python command-line utility that identifies the manufacturer of network devices from their MAC addresses, classifies devices by likely type, supports bulk lookups, and exports results to CSV or PDF.

## Features

- **Vendor lookup** — resolves any MAC address to its registered vendor using the IEEE OUI (Organizationally Unique Identifier) registry, bundled offline via the `manuf` library. No internet connection or API key needed at run time.
- **Device classification** — a keyword-based heuristic buckets each vendor into a device category (Mobile / Personal Device, Networking Equipment, IoT / Embedded Device, Computer / Workstation, Virtual Machine, Printer / Peripheral, Audio / Smart Home, or Other).
- **Locally administered / randomized MAC detection** — flags privacy-randomized addresses (common on modern phones, laptops, and VMs) instead of guessing a vendor for them, since those addresses aren't factory assigned.
- **Bulk lookup** — process a plain text file (one MAC per line) or a CSV file.
- **Export** — write results to CSV and/or a formatted PDF report with a device-category summary table.

## Setup

\`\`\`bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
\`\`\`

## Usage

\`\`\`bash
# Single MAC address
python3 mac_lookup.py -m 3C:5A:B4:12:34:56

# Bulk lookup from a text file (one MAC per line)
python3 mac_lookup.py -f sample_macs.txt

# Export to CSV and/or PDF
python3 mac_lookup.py -f sample_macs.txt --csv results.csv --pdf results.pdf

# Read MACs from stdin
cat sample_macs.txt | python3 mac_lookup.py -f -
\`\`\`

MAC addresses can be given in any common format: `AA:BB:CC:DD:EE:FF`, `AA-BB-CC-DD-EE-FF`, `AABB.CCDD.EEFF`, or bare `AABBCCDDEEFF`.

## How classification works

Each resolved vendor's full registered name is matched (case-insensitively) against keyword lists per category defined in `CLASSIFICATION_RULES` inside `mac_lookup.py`. It's intentionally simple and transparent — extend the lists there to add more vendors or categories.

## Testing

The tool was tested end-to-end on Kali Linux, covering:

| Step | Action | Result |
|------|--------|--------|
| 1 | Set up a Python virtual environment | `manuf` and `reportlab` installed cleanly |
| 2 | Single MAC lookup (`-m`) | Correctly resolved to vendor + category |
| 3 | Bulk lookup from `sample_macs.txt` (`-f`) | 8/9 addresses resolved successfully |
| 4 | CSV and PDF export (`--csv` / `--pdf`) | Both reports generated correctly |
| 5 | Live network test (real MACs from `arp -a`) | Correctly flagged as randomized/private addresses |

Edge cases confirmed to work correctly:
- **Documentation/private OUI ranges** (e.g. `AC:DE:48:...`) are labeled `Private`.
- **Locally administered / randomized MACs** (e.g. `02:00:00:...`) are flagged as `Randomized / Private` rather than assigned a false vendor.
- **Invalid input** (e.g. `not-a-mac-address`) is reported as an error without crashing the script.

## Project structure

\`\`\`
mac-vendor-lookup-tool/
├── mac_lookup.py       # main tool (CLI, lookup, classification, export)
├── requirements.txt    # Python dependencies
├── sample_macs.txt     # example input for testing
└── README.md
\`\`\`

## Possible extensions

- Add a `--json` export option.
- Add a simple web UI (e.g. Flask) around the same `MacVendorLookup` class.
- Extend `CLASSIFICATION_RULES` with more vendors, or load them from a config file.
- Cross-reference results with live network scan data (e.g. `arp -a` or `nmap`) to build an automatic device inventory.
