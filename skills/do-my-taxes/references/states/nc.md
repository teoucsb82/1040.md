# North Carolina

Read [README.md](README.md) first. The section is `north_carolina`:

```json
"north_carolina": {
  "county": "Wake",
  "other_adjustments": false,
  "other_credits": false,
  "bailey_retirement": 0,
  "railroad_pension": 0,
  "uniformed_services_retirement": 24000,
  "use_tax": {"purchases": 200, "sales_tax_paid": 0}
}
```

**The state locks its blank forms, so the packet has no North Carolina form.** It has pages that say what to type on each line. Tell them early: they open the state's own web-fill forms, copy the numbers, print, sign and mail. The links are on those pages. `setup_state.py NC` only downloads the instructions.

## Ask

- **`county`:** where they lived on December 31, 2025.
- **`use_tax`:** `0`, an amount, `"table"` if they have no records, or what they bought without North Carolina sales tax, with delivery, and any tax they paid to another state. The script uses the county's rate. Boats, aircraft and food go on other forms, so leave them out.
- **With any 1099-R,** all three of these, as the taxable amounts:
  - `bailey_retirement`: from a North Carolina state, North Carolina local or federal government pension, if the retiree had five years of service by August 12, 1989. The state's 401(k) and 457 plans count if they were paying in by that date. Other states' pensions, 403(b)s and local 457 plans don't.
  - `uniformed_services_retirement`: military retired pay after 20 years or a medical retirement, or survivor benefits from it. Don't repeat anything from the line above.
  - `railroad_pension`: the taxable part of railroad retirement on a green Form RRB-1099-R. North Carolina doesn't tax it. Don't repeat it in the other two
- **`other_adjustments`:** true for any of these, and the return stops:
  - an employer paid their student loans, or a student loan or mortgage was forgiven
  - bonus depreciation or Section 179, this year or in the last five
  - Opportunity Fund gains, or a business loss carried over
  - income earned on a reservation by a tribal member
  - hurricane relief from the state, or a deposit to a Personal Education Student Account
  - money from an old North Carolina 529 deduction spent on something else
  - paying back income they were taxed on in an earlier year
- **`other_credits`:** tax paid to another state, or a historic building.
- **`north_carolina_exempt`** on each `tax_exempt_interest` entry: the part from North Carolina, Puerto Rico, Guam or the Virgin Islands.
- `extension_payment` if they paid with Form D-410.

## Good to know

- **The printed 2025 booklet is out of date.** A July 2026 law changed 2025 returns. Real estate tax is no longer limited to $10,000, though mortgage interest and real estate tax together still stop at $20,000. The law also added a deduction for gambling losses, but this skill stops on gambling income. If they already filed with the old limit, an amended return may pay.
- Itemizing is separate from the federal choice. The script picks the larger one.
- The child deduction is only for children who got the federal child tax credit. The federal deductions for tips, overtime, car loans and seniors don't count here.
- No extra deduction for being 65 or blind, and no state earned income credit.
- Refunds from paper returns come by check. Direct deposit needs e-filing, and some people can do that for free at ncdor.gov/filing.
