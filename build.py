"""Build one page and one QR code per row of destinations.csv.

    pip install segno          (once)
    python build.py            uses BASE_URL below
    python build.py <url>      uses <url> instead, e.g. for a local test

Output:
    docs/destination_N/index.html   served by GitHub Pages (main branch, /docs folder)
    qr_codes/destination_N.png      one image per code
    qr_codes/print_sheet.html       every code, labelled, ready to print

To point a printed code somewhere new, change the name and address on its row,
run this again, then commit and push docs/. Never renumber rows. To retire a code,
blank its name and address: the page then says it isn't assigned.
"""
import csv
import html
import re
import sys
from pathlib import Path
from urllib.parse import quote

# The GitHub Pages address, e.g. "https://OWNER.github.io/REPO" (or your custom domain).
# This is baked into the printed codes, so settle it before printing.
BASE_URL = "https://nicole-ballas.github.io/Shelter_Navigation_Application"

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "docs"
QR_DIR = ROOT / "qr_codes"


def read_destinations():
    raw = (ROOT / "destinations.csv").read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")  # Excel's plain "CSV" format

    destinations = {}
    reader = csv.DictReader(text.splitlines())
    missing = {"number", "name", "address"} - set(reader.fieldnames or [])
    if missing:
        sys.exit(f"destinations.csv is missing column(s): {', '.join(sorted(missing))}")
    for row in reader:
        # Collapse stray and doubled spaces
        number, name, address = (
            " ".join((row[key] or "").split()) for key in ("number", "name", "address")
        )
        where = f"destinations.csv line {reader.line_num}"
        if not (number or name or address):
            continue
        if None in row:
            sys.exit(f"{where}: too many columns. Put quotes around the address.")
        if not re.fullmatch(r"[1-9][0-9]*", number):
            sys.exit(f"{where}: number must be a whole number, got '{number}'")
        if int(number) in destinations:
            sys.exit(f"{where}: number {number} is used twice")
        if bool(name) != bool(address):
            sys.exit(f"{where}: fill in both name and address, or blank both")
        destinations[int(number)] = (name, address)
    if not destinations:
        sys.exit("destinations.csv has no rows")
    return dict(sorted(destinations.items()))


def write_page(template, number, name, address):
    drop = "INACTIVE" if name else "ACTIVE"
    page = re.sub(rf"<!-- {drop} -->.*?<!-- /{drop} -->\n", "", template, flags=re.S)
    values = {
        "NAME": html.escape(name or "Location not assigned"),
        "ADDRESS": html.escape(address),
        "ADDRESS_URL": quote(address, safe=""),
    }
    page = re.sub(r"\{\{(\w+)\}\}", lambda m: values.get(m[1], m[0]), page)
    folder = SITE / f"destination_{number}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "index.html").write_text(page, encoding="utf-8")


def write_qr_codes(destinations, base_url):
    import segno

    QR_DIR.mkdir(exist_ok=True)
    cards = []
    for number, (name, address) in destinations.items():
        url = f"{base_url}/destination_{number}/"
        segno.make(url, error="m", micro=False).save(
            str(QR_DIR / f"destination_{number}.png"), scale=20, border=4
        )
        cards.append(
            f'<div class="card"><img src="destination_{number}.png" alt="">'
            f"<b>destination_{number}</b><span>{html.escape(name or 'Not assigned')}</span>"
            f"<small>{html.escape(address)}</small></div>"
        )
    (QR_DIR / "print_sheet.html").write_text(
        """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><title>Shelter QR codes</title>
<style>
  body { font-family: sans-serif; margin: 0.25in; }
  .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0.2in; }
  .card { border: 1px dashed #999; padding: 0.15in; text-align: center; break-inside: avoid; }
  .card img { display: block; width: 2.4in; margin: 0 auto; }
  .card b, .card span, .card small { display: block; margin-top: 4px; }
</style></head><body>
<p>Codes point to """
        + html.escape(base_url)
        + '</p>\n<div class="grid">\n'
        + "\n".join(cards)
        + "\n</div></body></html>\n",
        encoding="utf-8",
    )


def main():
    base_url = (sys.argv[1] if len(sys.argv) > 1 else BASE_URL).strip().rstrip("/")
    if base_url and not re.match(r"https?://[^/\s]+", base_url):
        sys.exit("The base URL must start with http:// or https://")

    destinations = read_destinations()
    template = (ROOT / "destination_template.html").read_text(encoding="utf-8")
    for number, (name, address) in destinations.items():
        write_page(template, number, name, address)

    # If a row was deleted, its old page must not keep sending people to the old address.
    for folder in SITE.glob("destination_*"):
        number = folder.name.removeprefix("destination_")
        if number.isdigit() and int(number) not in destinations:
            write_page(template, int(number), "", "")
            print(f"{folder.name} is no longer in the CSV; its page now says 'not assigned'")
    (SITE / ".nojekyll").touch()  # tells GitHub Pages to serve the files as they are
    print(f"Wrote {len(destinations)} pages to {SITE}")

    if base_url:
        write_qr_codes(destinations, base_url)
        print(f"Wrote {len(destinations)} QR codes to {QR_DIR}, pointing to {base_url}")
    else:
        print("No QR codes written: set BASE_URL in build.py to your site's address first.")


if __name__ == "__main__":
    main()
