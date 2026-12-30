# Changelog

Versions follow [semantic versioning](https://semver.org). A new tax year or state raises the minor version. A fix to a wrong number always gets its own release, and says who was affected.

## 0.2.0 (2026-12-29)

Adds the federal earned income credit. Returns that used to stop with "may qualify for the earned income credit" now work.

- Form 1040 line 27a and Schedule EIC, for people with and without children
- Children who live with you but are someone else's dependent (Form 8332) count for the credit
- Checked against every row of the printed 2025 EIC Table
- `return.json` has a new `eitc` section, required when income is under the credit's limit, and `months_lived_with_you` for each child
- California returns with income of $32,900 or less still stop, because CalEITC isn't covered yet

## 0.1.0 (2026-12-29)

First release, for tax year 2025.

- Federal Form 1040 with Schedules 1-A, B and 8812
- California Form 540 and Schedule CA for full-year residents
- PDF packet with a cover sheet, completed forms, and print, sign and mail steps
- Line-by-line CSV and OpenTaxSolver exports
- Offline search over the federal tax code, California income tax law and IRS instructions
