# Roadmap

What the skill can't do yet, in the order I plan to build it. There are no dates, because the IRS and the states set some of them. If a missing item stops your return, [open an issue](https://github.com/teoucsb82/1040.md/issues) and say which one. That can move it up.

**Version 1.0** is personal returns in every state, plus LLCs and small C corporations: parts 1 to 7 below. **Version 2.0** adds S corporations and business returns in every state. Both follow lists of IRS and state forms, and every rule comes from a government source.

## 1. Tax year 2026, ready to file

- The last federal forms, once the IRS posts them: Schedule A, Schedule 3-A, Forms 8949 and 8995, and the Form 1040 instructions
- California Form 540, once the state posts it

This one goes first whenever the forms come out.

## 2. Common reasons a return stops

- Retirement money that needs Form 5329 or Form 8606: exceptions to the early withdrawal tax, Roth conversions and nondeductible IRA contributions
- Self-employed health insurance and retirement plans
- Marketplace policies shared between two families, or for people who married during the year
- Married filing separately
- Incomes over $500,000, and the alternative minimum tax
- Home sales and rental income
- K-1 income, gambling and other income
- Home energy and clean vehicle credits

## 3. More states

Personal returns, in waves. After each wave, the shared parts get rebuilt from what went wrong before the next one starts.

1. ~~New York and Illinois~~ Done, in 0.12.0
2. ~~Move California onto the base the other two share~~ Done
3. ~~Pennsylvania, Ohio, New Jersey, Virginia and Oregon~~ Done, in 0.13.0
4. ~~North Carolina and Michigan, as numbers to copy, because both lock their forms~~ Done, in 0.14.0. The shared parts were rebuilt from all ten states in 0.14.1
5. ~~Massachusetts, Colorado, Maryland, Georgia, Minnesota, Arizona, Connecticut, Utah, Wisconsin and Indiana~~ Done, in 0.15.0. Next comes tracing every number (below), then the savings planner (part 4), and only then the next wave
6. District of Columbia, New Hampshire, South Carolina, Kansas, Hawaii, Vermont, Rhode Island, Alabama, Maine and Nebraska, then another update
7. Montana, Iowa, Kentucky, Louisiana, Delaware, Idaho, New Mexico, Arkansas, North Dakota, Mississippi and West Virginia, then Oklahoma and Missouri

**Next: trace every number.** Each line of the return will show the document and box it came from, how it was worked out, and the rule behind it. Anything you only said out loud gets marked "no document". Accountants need this to check a return without redoing it, the savings planner needs it for its risk levels, and adding it later would mean going back over every state. From then on, no state ships without it.

The order goes by population and by the share of adults with a college degree, counted equally ([2025 population](https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/state/totals/) and [2024 education](https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/1YRData/) from the Census Bureau). Texas, Florida, Washington and the other states without a tax on wages don't need a return for them.

A state only ships after its printed tax tables or worked examples match. Once the states are in, these come next, in every one of them:

- Part-year residents, and people with income in two states
- Amended state returns
- City and school district returns, such as Detroit's and Ohio's
- California's earned income credit (CalEITC)

Want yours sooner? [Open an issue](https://github.com/teoucsb82/1040.md/issues/new/choose) and ask for it.

## 4. A savings planner

Hand over everything in one folder, in any format: bank exports, 1099s, receipts, photos, old returns. It comes right after tracing every number (part 3). The skill already sorts tax documents, asks questions and looks for missed savings. This joins those steps and adds a planner, `plan.py`.

1. **Read it all.** List every file and what was found in it. Say which ones couldn't be read, instead of skipping them.
2. **Interview.** Confirm what it saw, then ask only about what's missing or doesn't match.
3. **Try combinations.** Run the real tax math on many versions of the return, federal and state together, because one change can cancel another. Examples: an IRA or HSA payment, itemizing in one place but not the other, gifts moved into one year, stock sold now or in January.
4. **Rank them.** Show dollars saved, what each one costs in cash, its deadline, and whether it helps the return being filed or only next year's.

Each idea gets a risk level, with the rule behind it and the records it needs:

- **Low:** the rule is clear and the papers are there. A standard deduction, or an HSA payment within the limit.
- **Medium:** the rule allows it, but it depends on facts the IRS could question. A home office, or the business share of a phone or car.
- **Not offered:** anything the facts or the law don't support. Calling personal spending a business expense isn't a risk level.

People choose how far to go, and low is where it starts. Medium ideas never go on the return until they confirm the facts.

## 5. Small businesses

- LLCs: one owner first, then several owners (Form 1065 and K-1s), and California Form 568
- Bigger C corporations: a balance sheet (Schedules L, M-1 and M-2) and equipment
- 2026 corporate returns, once the forms are out

## 6. Less common situations

- Equipment depreciation, actual car expenses, and businesses with employees
- Household employees
- Foreign accounts and foreign income
- IRS identity PINs
- Amending years before 2025

## 7. Before it's called 1.0

- 2026 returns filed with the final forms
- Real returns mailed and accepted, federal and state
- A review by a tax professional, with what they looked at and the errors they found published
- Tests of the interview, not only the math: made-up taxpayers with scripted answers, with the failures published
- A public list of wrong numbers: which versions, which lines, and who should amend
- The TurboTax file imported into TurboTax itself

Nice to have by then: one command that says what's still missing before you start, a script for the yearly update, and advice on next year's estimated payments and W-4.

## 8. Version 2.0

- S corporations (Form 1120-S)
- Business returns in every state. Today it's only California, plus Delaware's franchise tax
- C corporations with income from several states

## Telling people about it

- A web address of its own, before 2026 filing starts. Google doesn't show a separate site name for a project on github.io
- A public launch, once the 2026 forms are final and people other than me have finished returns with it

## Not planned

- **E-filing.** The IRS only takes e-filed returns through approved providers. You can mail the packet or copy the numbers into e-file software.
