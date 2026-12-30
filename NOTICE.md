# Sources

The MIT license covers this project's own code and writing. The government material below is not ours, and no copyright is claimed in it.

| Folder | Source | Version |
|---|---|---|
| `knowledge/us-code` | Office of the Law Revision Counsel, [uscode.house.gov](https://uscode.house.gov) | Title 26, release point 119-162not155 |
| `knowledge/ca-law` | California Legislature, [leginfo bulk data](https://downloads.leginfo.legislature.ca.gov) | Archive dated November 30, 2026 |
| `knowledge/irs/2025` | Internal Revenue Service, [irs.gov](https://www.irs.gov/forms-instructions) | 2025 instructions and publications |
| `forms/2025` | Internal Revenue Service | 2025 forms |
| `do-corporate-taxes/knowledge/irs/2025` and its `forms/2025` | Internal Revenue Service | 2025 instructions, and the latest version of each form |
| `do-corporate-taxes/knowledge/de-law` | State of Delaware, [delcode.delaware.gov](https://delcode.delaware.gov/title8/) | Title 8, chapter 5 and section 391, read December 29, 2026 |

State forms and instructions are not in this repository. `setup_state.py` downloads them from ftb.ca.gov, tax.ny.gov or tax.illinois.gov and checks them against known checksums. Each state's amounts and their sources are in `data/2025`. The corporate skill has its own `setup_california.py`.

The text was converted from XML and PDF, and amendment notes were removed. It isn't an official copy. When it matters, read the original.

This project is not affiliated with the IRS, the States of California, Delaware, Illinois or New York, Anthropic or OpenTaxSolver.
