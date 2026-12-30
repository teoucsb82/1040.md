# Roadmap

What the skill can't do yet, in the order I plan to build it. There are no dates, because the IRS and the states set some of them. If a missing item stops your return, [open an issue](https://github.com/teoucsb82/1040.md/issues) and say which one. That can move it up.

## 1. Tax year 2026, ready to file

- The last federal forms, once the IRS posts them: Schedule A, Schedule 3-A, Forms 8949 and 8995, and the Form 1040 instructions
- California Form 540, once the state posts it

This one goes first whenever the forms come out.

## 2. Common reasons a return stops

- Retirement money that needs Form 5329 or Form 8606: exceptions to the early withdrawal tax, Roth conversions and nondeductible IRA contributions
- Self-employed health insurance and retirement plans
- Marketplace policies shared between two families, or for people who married during the year

## 3. More states

Personal returns, in waves. After each wave, the shared parts get rebuilt from what went wrong before the next one starts.

1. ~~New York and Illinois~~ Done, in 0.12.0
2. ~~Move California onto the base the other two share~~ Done
3. ~~Pennsylvania, Ohio, New Jersey, Virginia and Oregon~~ Done, in 0.13.0
4. North Carolina and Michigan as numbers only. Both lock their PDFs against changes, so the skill will do the math and list what to type on each line of the state's own form. Then rebuild the shared parts from what these states taught us
5. Massachusetts, Colorado, Maryland, Georgia, Minnesota, Arizona, Connecticut, Utah, Wisconsin and Indiana, then another update
6. District of Columbia, New Hampshire, South Carolina, Kansas, Hawaii, Vermont, Rhode Island, Alabama, Maine and Nebraska, then another update
7. Montana, Iowa, Kentucky, Louisiana, Delaware, Idaho, New Mexico, Arkansas, North Dakota, Mississippi and West Virginia, then Oklahoma and Missouri

The order goes by population and by the share of adults with a college degree, counted equally ([2025 population](https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/state/totals/) and [2024 education](https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/1YRData/) from the Census Bureau). Texas, Florida, Washington and the other states without a tax on wages don't need a return for them.

A state only ships after its printed tax tables or worked examples match. Part-year residents, people with income in two states, and amended state returns aren't covered anywhere yet. California also still needs its earned income credit (CalEITC).

Want yours sooner? [Open an issue](https://github.com/teoucsb82/1040.md/issues/new/choose) and ask for it.

## 4. Businesses

- LLCs: one owner first, then several owners (Form 1065 and K-1s), and California Form 568
- Bigger C corporations: a balance sheet (Schedules L, M-1 and M-2), equipment, and income from several states
- 2026 corporate returns, once the forms are out

## 5. Less common situations

- Home sales and rental income
- Equipment depreciation, actual car expenses, and businesses with employees
- Alternative minimum tax
- K-1 income, gambling and other income
- Household employees
- Foreign accounts and foreign income
- Amending years before 2025

## Not planned

- **E-filing.** The IRS only takes e-filed returns through approved providers. You can mail the packet or copy the numbers into e-file software.
