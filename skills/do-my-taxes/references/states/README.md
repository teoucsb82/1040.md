# State returns

Read this for any state return, then the state's own file here. This page has what every state asks. Each state's file has only what's different.

## Every state

- `states`: `[{"state": "IL", "residency": "full_year"}]`. Only full-year residents work so far. Anything else stops, and the federal return still works.
- **W-2 boxes 15 to 17** go in each W-2's `state` list. If another state shows up there, the state return usually stops.
- **1099s with state tax withheld:** add `<state>_withheld` to that entry, such as `illinois_withheld`. On a joint return, interest and dividend entries with it also need `owner`.
- **Estimated payments:** `estimated_payments.<state>`.
- **`use_tax`:** tax on things bought without sales tax. A state's own file says when it wants something else here, or nothing. Use the amount, `0`, or `"table"` for the state's own estimate when they have no records. Ask first. Don't pick 0 for them.
- **`us_government_dividends`:** needed when there are dividends, unless the state's file says otherwise. It's the part a fund earned from US government bonds, which states can't tax. The fund's yearly tax notice says how much.
- Treasury interest is already in `us_treasury` on each interest entry.
- **Money accounts and Social Security numbers** never go in `return.json`. The packet says where to write them.

Download the state's blank forms once, before building the packet: `python3 scripts/setup_state.py IL`. That also makes its instructions searchable: `python3 scripts/search.py "property tax" --in il`. If a state's website refuses the download, the script prints each link and where to save the file. Run it again afterward to check the files.
