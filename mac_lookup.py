#!/usr/bin/env python3
"""
MAC Address Vendor Lookup Tool
================================
Identifies the manufacturer of network devices from their MAC addresses,
classifies devices by likely type, supports bulk lookups, and exports
results to CSV or PDF.

Vendor data comes from the IEEE OUI (Organizationally Unique Identifier)
registry, bundled offline via the `manuf` package -- no internet
connection is required at run time.

Usage:
    # Single MAC address
    python3 mac_lookup.py -m 3C:5A:B4:12:34:56

    # Bulk lookup from a text file (one MAC per line)
    python3 mac_lookup.py -f macs.txt

    # Bulk lookup from a CSV file (a column named 'mac' or first column)
    python3 mac_lookup.py -f macs.csv

    # Export results
    python3 mac_lookup.py -f macs.txt --csv results.csv --pdf results.pdf

    # Read from stdin
    cat macs.txt | python3 mac_lookup.py -f -
"""

import argparse
import csv
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from manuf import manuf

MAC_RE = re.compile(
    r"^([0-9A-Fa-f]{2}[:\-\.]?){5}[0-9A-Fa-f]{2}$"
)

# --------------------------------------------------------------------------
# Device classification
# --------------------------------------------------------------------------
# Simple, transparent keyword-based heuristic: match vendor name substrings
# against known categories. This is intentionally simple and easy to extend.
CLASSIFICATION_RULES = [
    ("Mobile / Personal Device", [
        "apple", "samsung electronics", "xiaomi", "huawei", "oneplus",
        "google", "oppo", "vivo", "motorola", "lg electronics", "htc",
        "sony mobile", "nokia",
    ]),
    ("Networking Equipment", [
        "cisco", "juniper", "netgear", "tp-link", "d-link", "ubiquiti",
        "mikrotik", "aruba", "ruckus", "extreme networks", "fortinet",
        "belkin", "linksys", "asustek", "huawei technologies",
        "arista networks", "netgem", "zyxel",
    ]),
    ("IoT / Embedded Device", [
        "raspberry pi", "espressif", "particle", "arduino", "sonoff",
        "shelly", "tuya", "nest", "ring", "wyze", "tp-link iot",
        "silicon labs", "nordic semiconductor",
    ]),
    ("Computer / Workstation", [
        "dell", "hewlett packard", "hp inc", "lenovo", "intel corporate",
        "asustek computer", "microsoft", "toshiba", "acer", "msi",
        "gigabyte",
    ]),
    ("Virtual Machine", [
        "vmware", "virtualbox", "microsoft hyper-v", "parallels",
        "xensource", "qemu",
    ]),
    ("Printer / Peripheral", [
        "canon", "epson", "brother industries", "xerox", "ricoh",
        "lexmark",
    ]),
    ("Audio / Smart Home", [
        "sonos", "bose", "amazon technologies", "philips", "logitech",
    ]),
]

PRIVATE_MAC_LABEL = "Locally Administered / Randomized (private)"


def normalize_mac(raw: str) -> str:
    """Normalize a MAC string to AA:BB:CC:DD:EE:FF (upper-case, colon-separated)."""
    hex_only = re.sub(r"[^0-9A-Fa-f]", "", raw)
    if len(hex_only) != 12:
        raise ValueError(f"'{raw}' is not a valid MAC address")
    pairs = [hex_only[i:i + 2] for i in range(0, 12, 2)]
    return ":".join(pairs).upper()


def is_locally_administered(mac: str) -> bool:
    """The 2nd least-significant bit of the first octet marks a locally
    administered (often randomized/private) address rather than a
    factory-assigned, vendor-registered one."""
    first_octet = int(mac.split(":")[0], 16)
    return bool(first_octet & 0b00000010)


def classify_vendor(vendor: str) -> str:
    if not vendor:
        return "Unknown"
    v = vendor.lower()
    for category, keywords in CLASSIFICATION_RULES:
        if any(k in v for k in keywords):
            return category
    return "Other / Unclassified"


@dataclass
class LookupResult:
    input_mac: str
    mac: str = ""
    vendor: str = ""
    vendor_long: str = ""
    category: str = ""
    valid: bool = True
    error: str = ""


class MacVendorLookup:
    def __init__(self):
        self._parser = manuf.MacParser()

    def lookup(self, raw_mac: str) -> LookupResult:
        raw_mac = raw_mac.strip()
        if not raw_mac:
            return LookupResult(input_mac=raw_mac, valid=False, error="empty")
        try:
            mac = normalize_mac(raw_mac)
        except ValueError as e:
            return LookupResult(input_mac=raw_mac, valid=False, error=str(e))

        if is_locally_administered(mac):
            return LookupResult(
                input_mac=raw_mac,
                mac=mac,
                vendor=PRIVATE_MAC_LABEL,
                vendor_long=PRIVATE_MAC_LABEL,
                category="Randomized / Private",
                valid=True,
            )

        info = self._parser.get_all(mac)
        vendor = info.manuf or "Unknown"
        vendor_long = info.manuf_long or vendor
        category = classify_vendor(vendor_long if vendor != "Unknown" else "")
        if vendor == "Unknown":
            category = "Unknown"

        return LookupResult(
            input_mac=raw_mac,
            mac=mac,
            vendor=vendor,
            vendor_long=vendor_long,
            category=category,
            valid=True,
        )

    def lookup_bulk(self, raw_macs) -> list:
        return [self.lookup(m) for m in raw_macs]


# --------------------------------------------------------------------------
# Input parsing
# --------------------------------------------------------------------------
def read_macs_from_file(path: str) -> list:
    if path == "-":
        text = sys.stdin.read()
        lines = text.splitlines()
    else:
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"No such file: {path}")
        if p.suffix.lower() == ".csv":
            macs = []
            with p.open(newline="", encoding="utf-8") as f:
                sample = f.read(4096)
                f.seek(0)
                has_header = csv.Sniffer().has_header(sample) if sample.strip() else False
                reader = csv.reader(f)
                rows = list(reader)
            start = 0
            col = 0
            if rows:
                header = [h.strip().lower() for h in rows[0]]
                if "mac" in header:
                    col = header.index("mac")
                    start = 1
                elif has_header:
                    start = 1
            for row in rows[start:]:
                if row and len(row) > col and row[col].strip():
                    macs.append(row[col].strip())
            return macs
        else:
            lines = p.read_text(encoding="utf-8").splitlines()

    macs = []
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        macs.append(line)
    return macs


# --------------------------------------------------------------------------
# Export
# --------------------------------------------------------------------------
def export_csv(results, path: str):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Input", "MAC Address", "Vendor", "Vendor (full name)", "Device Category", "Status"])
        for r in results:
            status = "OK" if r.valid else f"Error: {r.error}"
            writer.writerow([r.input_mac, r.mac, r.vendor, r.vendor_long, r.category, status])


def export_pdf(results, path: str, title: str = "MAC Address Vendor Lookup Report"):
    from reportlab.lib.pagesizes import letter, landscape
    from reportlab.lib import colors
    from reportlab.lib.units import inch
    from reportlab.platypus import (
        SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    )
    from reportlab.lib.styles import getSampleStyleSheet

    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(
        path, pagesize=landscape(letter),
        topMargin=0.5 * inch, bottomMargin=0.5 * inch,
        leftMargin=0.5 * inch, rightMargin=0.5 * inch,
    )
    story = []
    story.append(Paragraph(title, styles["Title"]))
    story.append(Paragraph(
        f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M')} &mdash; "
        f"{len(results)} address(es) processed",
        styles["Normal"],
    ))
    story.append(Spacer(1, 16))

    header = ["Input", "MAC Address", "Vendor", "Category", "Status"]
    data = [header]
    from reportlab.platypus import Paragraph as _P
    cell_style = styles["Normal"]
    cell_style.fontSize = 8.5
    for r in results:
        status = "OK" if r.valid else f"Error: {r.error}"
        data.append([
            r.input_mac, r.mac, r.vendor, r.category,
            _P(status, cell_style) if not r.valid else status,
        ])

    table = Table(data, repeatRows=1, colWidths=[1.6 * inch, 1.6 * inch, 3.2 * inch, 2 * inch, 1.6 * inch])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2E3440")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F4F8")]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D0D4DA")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(table)

    # Summary of categories
    story.append(Spacer(1, 20))
    story.append(Paragraph("Device Category Summary", styles["Heading2"]))
    counts = {}
    for r in results:
        if r.valid:
            counts[r.category] = counts.get(r.category, 0) + 1
    summary_data = [["Category", "Count"]] + [[k, str(v)] for k, v in sorted(counts.items(), key=lambda x: -x[1])]
    summary_table = Table(summary_data, colWidths=[3 * inch, 1 * inch])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4C566A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D0D4DA")),
    ]))
    story.append(summary_table)

    doc.build(story)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def print_table(results):
    col_widths = [17, 18, 28, 22]
    header = ["MAC Address", "Vendor", "Full Vendor Name", "Category"]
    print("  ".join(h.ljust(w) for h, w in zip(header, col_widths)))
    print("-" * (sum(col_widths) + 2 * (len(col_widths) - 1)))
    for r in results:
        if not r.valid:
            print(f"[!] {r.input_mac}: {r.error}")
            continue
        row = [r.mac, r.vendor[:26], r.vendor_long[:26], r.category]
        print("  ".join(str(c).ljust(w) for c, w in zip(row, col_widths)))


def main():
    ap = argparse.ArgumentParser(
        description="MAC Address Vendor Lookup Tool - identify device manufacturers from MAC addresses",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("-m", "--mac", help="A single MAC address to look up")
    src.add_argument("-f", "--file", help="Path to a file with one MAC per line, or a CSV file (use '-' for stdin)")

    ap.add_argument("--csv", metavar="PATH", help="Export results to a CSV file")
    ap.add_argument("--pdf", metavar="PATH", help="Export results to a PDF file")
    ap.add_argument("--quiet", action="store_true", help="Suppress the console table (useful with --csv/--pdf)")

    args = ap.parse_args()

    tool = MacVendorLookup()

    if args.mac:
        raw_macs = [args.mac]
    else:
        try:
            raw_macs = read_macs_from_file(args.file)
        except FileNotFoundError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)
        if not raw_macs:
            print("No MAC addresses found in input.", file=sys.stderr)
            sys.exit(1)

    results = tool.lookup_bulk(raw_macs)

    if not args.quiet:
        print_table(results)
        valid = sum(1 for r in results if r.valid)
        print(f"\n{valid}/{len(results)} address(es) resolved successfully.")

    if args.csv:
        export_csv(results, args.csv)
        print(f"[+] CSV report written to {args.csv}")

    if args.pdf:
        export_pdf(results, args.pdf)
        print(f"[+] PDF report written to {args.pdf}")


if __name__ == "__main__":
    main()
