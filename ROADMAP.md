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

## 3. Businesses

- LLCs: one owner first, then several owners (Form 1065 and K-1s), and California Form 568
- Bigger C corporations: a balance sheet (Schedules L, M-1 and M-2), equipment, and income from several states
- 2026 corporate returns, once the forms are out

## 4. More states

Personal returns, in waves. After each wave, the shared parts get rebuilt from what went wrong before the next one starts.

1. New York and Illinois. They're very different: New York has rising rates and city taxes, and Illinois has one flat rate
2. Compare those two with California, and write down the common steps, code and tests
3. Five more states, then update California, New York and Illinois with anything learned
4. Ten more, then another update
5. Ten more, then another update
6. The rest

A state only ships after its printed tax tables or worked examples match. California also still needs part-year residents, its earned income credit (CalEITC) and amended returns.

Want yours sooner? [Open an issue](https://github.com/teoucsb82/1040.md/issues/new/choose) and ask for it.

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
