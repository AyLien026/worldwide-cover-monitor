# Monthly letter price checks

Run from the repository root with Python 3.12 and Poppler's pdftotext installed.

    python -m unittest discover -s tests -p test_postage_checks.py -v
    python postage/check_postage.py --dry-run

Omit the dry-run flag to save check results and the scan date. The scanner
never sets prices, verification status or effective dates. The separate
announcement watcher looks for newly published tariffs.

## Coverage

Use check_postage.target(record, date) to determine coverage. Counting
watch_token alone misses the rules in price_rules.py. A rule takes precedence
over any legacy literal. Only reviewed entries qualify. As in the directory,
an approved and explicitly reviewed schedule can qualify independently of an
unverified base price. Schedules without amounts and pending approvals do not
replace the base price.

## Adding a source

Inspect the postal operator's official text and destination columns.
Add a rule by record ID in price_rules.py. Match a product, weight tier or
zone and use {standard}, {economy} and/or {priority} for the current amounts.
Use a one-based page number for PDFs, including extensionless PDF downloads.
Use live=True when the base URL is a rolling price table that should also
be checked after the announced rate takes effect. Otherwise a scheduled URL
is used once active. Add a DATED_RULES entry when the new table has a
different layout. Check both sides of the effective date with test samples.

Each source/page is fetched once per run. A match is a text signal only.
A dated PDF may remain available after a replacement is published.
Price changes and layout changes can both require review. Image-only files
and sites requiring client-side rendering need a separate manual check.
