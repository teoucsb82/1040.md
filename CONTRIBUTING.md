# Contributing

Found a problem, or want something added? [Open an issue](https://github.com/teoucsb82/1040.md/issues/new/choose) and pick a form. Wrong numbers get fixed first.

**Use made-up names and amounts. Never post a real return, W-2 or Social Security number.** Issues are public.

## No pull requests

This repo only takes issues. Pull requests are turned off for everyone except the maintainer. Want a state, a form or a fix? Open an issue and link the official rule.

The rest of this page is the maintainer's own checklist.

## Add a tax year

1. Copy `data/2025` to the new year. Update every amount from the official instructions, not from news articles.
2. Add the new blank forms to `forms/YEAR` and update `scripts/formmap.py`. The IRS renumbers fields every year.
3. Extract the new printed tax tables with `tests/extract_tables.py`. Every row has to match.
4. Rebuild the instructions with `tools/build_knowledge.py`.
5. Print both sample packets and look at every page.

## Add a state

Each state is one file in `scripts/states` that inherits from `State` in `base.py` and changes only what's different there. Illinois is the simple example and New York the hard one.

1. Look the state up in `tools/state_forms.json`. It has tested links to the official forms and instructions, the state's rules for paper returns, and what's known to go wrong. Then check the blank forms yourself. Open each one with pypdf, run `pdfinfo` to see if it's encrypted, and search the instructions for "substitute", "facsimile" and "handwritten". If the state locks its forms or won't take ones filled this way, never work around that. Do it as numbers only, below.
2. Download the official instructions, every form a full-year resident might need, and the printed tax tables. Read all of it before writing code.
3. Put every amount in `data/YEAR/<state>.json`, with its sources, and each form's address and checksum.
4. Write `scripts/states/xx.py`: `compute()` for the math, `forms()` for the paper, `filing()` for the mailing page. Then add it to the index in `states/__init__.py`. Work test first: take the expected number from the official instructions, write the test, watch it fail, then write the code. Never copy an expected number from the code's own output.
5. Write `references/states/xx.md` with only what's different from the shared README there, and a made-up family in `examples/states/xx.json`.
6. `tests/test_states.py` then checks the new state by itself. Add `tests/test_state_xx.py` with numbers worked out by hand from the instructions.
7. Compare every row of the printed tax table, and random returns against OpenTaxSolver if it does that state. When they differ, the state's instructions decide.
8. Print packets that use every form, and look at every page. Tests can't tell when a number is in the wrong box.

### What `base.py` already does

Look here before writing a helper. The first ten states each wrote most of these again. Splitting a couple's income between them isn't here yet: Virginia, Delaware, the District of Columbia and West Virginia each have their own.

| You need | Use |
| --- | --- |
| Tax withheld, for each person | `self.withheld(ret, fd)`, or `self.w2s(fd)` and `self.payers(ret, people)` for each form |
| Other payments | `self.estimated(ret)`, `self.extension(q)`, `self.last_years_credit(q)` |
| Interest from other states' bonds | `self.other_bonds(ret, why)`. Add up the exact amounts, then round |
| US government interest | `self.government_interest(fd, q)` |
| Taxable 1099-R money, checked against the federal return | `self.taxed_retirement(ret, F)` |
| Use tax | `self.use_tax(q, income, table)` |
| Pay from a state with an agreement | `SAME_TAX`, and `self.withheld_elsewhere(fd)` for the note |
| An answer in dollars, by person, or as part of a total | `self.amount`, `self.by_person`, `part_of`. `self.people_in` is for answers by person that aren't dollars |
| Stopping on something that isn't covered | `self.stop_on(q, other_credits="Why")` |
| A percentage, or a row of a table | `percent`, `up_to` ("but not over"), `under` ("but less than") |
| The line-by-line file | `line_sheets(LABELS, {form: amounts})` |
| A Social Security number in three boxes | `split_ssn` in `names.py` |
| A different step about Certified Mail | `mail_step` in `filing()`. Georgia says certified mail slows a return down |
| Ovals to fill in instead of an X | `pdfkit.fill(..., ovals=keys)` |
| A link that doesn't end in the file's name | `"file"` beside its `url` in the data file |

If two states need the same new thing, put it in `base.py`, with a test in `tests/test_state_base.py`.

### Numbers only

Some states encrypt their PDFs and don't allow changes, like North Carolina and West Virginia. Others are open but have no boxes, like Connecticut and New Mexico. For a state like that the skill does all the math, and the packet lists what to type on each line of the state's own form. `nc.py` is the example.

- Set `PRINTS = False` and leave `MAPS` empty. In the data file, `blank_forms` has a link for each form, by the same name used in `sheets`.
- If the forms have no boxes to type in, also set `BY_HAND = True` and `WHY_NO_FORMS`, as `ct.py` does. The packet then says to print and write.
- `sheets` needs every line someone has to type, in the form's order, counts and percentages included.
- `filing()` also returns `fill_in`: circles, checkboxes, codes, and a reminder to type the Social Security numbers.
- Some booklets don't allow copying their text either (`copy:no` in `pdfinfo`). Leave `forms` empty for those, and link to the booklet.

Every state also needs a list of where its lines come from, in `data/2025/trace/xx.json`. Without one the tests fail.

- Each line has either a formula (`how`), or a plain sentence (`say`) with the lines (`lines`) and answers (`from`) it depends on. Copy the shape of `utah.json`.
- Each line also has its `rule`: a source from the state's data file, a page, and 3 to 15 words quoted from that page.
- `tests/trace_cases/xx.json` has made-up returns that together reach every line.
- `python3 tests/test_trace_lists.py XX` changes one number at a time and checks that every line that moves leads back to it. `python3 tools/check_trace.py XX` looks up every quote on its official page.
- A form with a page for each person or business goes in `PAGES` in `tracing.py`. Never put someone's name in a line's name.
- Do this slowly. Looking up each rule again found wrong numbers in most of the first 20 states. The usual mistake was treating "can be claimed as a dependent" and "was claimed" as the same thing.

What went wrong so far:

- PDF field names lie. New York's Form IT-1099-R calls box 14 "Box 12a", so the tax landed one box too low.
- Printed tables can start a bracket at an amount with cents, even though the instructions show whole dollars.
- Codes, such as school districts, have to come from the state's own page. A remembered one was wrong.
- States copy federal numbers but not federal limits. Property tax caps, child care limits and itemizing rules often differ.
- If two rows of the same table give the same tax, choose the larger deduction, as the instructions say.
- Python 3.9 can't reuse the same quotes inside an f-string. Run the tests on 3.9 as well as a newer version.
- Some PDFs reuse one box name, or split a name at its periods. Check for duplicates before mapping, and set `FULL_NAMES` if joining the parents' names fixes it. Then map by where the box is on the page, not by what it's called.
- Some blank forms have pages of instructions behind them. Keep only the form.
- A state can owe people a credit that has no line on its form, as with the Working Pennsylvanians Tax Credit. Look at the state's list of credits too, not only its forms.
- Not every state starts from federal income. Check each federal number before using it.
- States have rules for how to write numbers. New York wants no commas and a minus sign for losses, and its first release printed commas. Look for "commas" in the instructions, and set `WRITE`.
- Ohio's scanners skip handwriting on a form filled by computer. If a state says that, the mailing page has to tell people to type the numbers in, not write them.
- Filling a form drops the values it came with. Compare each page with the blank one, because some of those values are supposed to print.
- Some forms have a box for each digit, cents included. Fill them from the right, and look at the printed page to see that every digit sits in its box.
- New Jersey's table and its rate schedule subtract slightly different amounts in one bracket. Copy both as printed, and test every row of the table.
- Booklets go out of date. Four of the ten states added in 0.15.0 changed their 2025 rules in 2026. Look for this year's laws, and read each bill itself: old and new text sit side by side, so a text search can miss a date.
- Random returns rarely reach narrow credits. Aim some at each one, and count how many got there. Then plant an error to see if the comparison notices.
- If the same person writes the code and the second calculation, a misread rule is wrong in both. Say so in the release notes, and list the likeliest places.
- Read the small print at the top of each form. It says what to attach, and which boxes are required.
- A form's hidden text can differ from what it prints. Massachusetts has $1,700 hidden behind a printed $700.
- Some state sites refuse programs. Get those files with a normal browser, and tell people how in `xx.md`. Never work around a lock or a login.
- When the booklet and the law disagree, or neither answers, stop and say so. If the difference is only a possible extra credit, give the smaller amount with a note.
- OpenTaxSolver has mistakes too. When it disagrees, find the line in the state's instructions before changing anything.
- Some credits can't be combined with other breaks. Work the return out both ways and keep the cheaper one, as Virginia's does.
- A state can change its instructions after filing season starts. Virginia reissued its booklet in May 2026. Check the revision date.
- A law passed after the booklet was printed can change it. North Carolina's of July 2026 raised the property tax limit and added a deduction for 2025. Check the state's notices page and read the statute as it is today.
- Printed tables can say "at least" and "less than", so the top of a row belongs to the next one.
- An answer named `account` sets off the check for private numbers, and so does one with `social_security` in it. Use another name. Only `prepare.py` runs that check, so run the example through it and not just the engine.
- A booklet can say more than the law does. Oregon's denies the standard deduction to everyone without a green card, and the statute only names nonresidents. When a rule looks harsh, read the statute. If they disagree, stop and say so.
- A form can ask for "actual size" printing or capital letters at the top of page 1. Put it on the mailing page.
- `or` can't be a Python module name, so Oregon's file is `or_.py`. Indiana's needs the same.
- Add amounts with their cents and round the total. Five states rounded each bond first, and came out $1 off.
- A shared test may use a new state as its example of one that isn't supported. New Hampshire is safe, because it has no return.
- "Can be claimed as a dependent" on a joint return trips up almost every credit. Colorado's was wrong until 0.16.1. Test it for each spouse, on every credit.
- Never round up with `-(-a // b)` on a `Decimal`. Python cuts it off instead of rounding down, so the answer comes out one step low. With whole numbers it works.
- Change the amounts in the data file one at a time, and see if a test notices. The ones nobody notices need a test.
- Print each form with only one of its lines used. A person's or a year's column has to stay where it is when the one before it is zero.
- Look for a decimal point or cents already printed beside a box. North Dakota's "0.20" landed next to a printed point.
- A link without a year in it can hold next year's form by now. Open it and read the year.
- Check what the federal side stops on before building a form. Mississippi's page for a fifth dependent could never be used.
- Don't edit files while the whole test suite is running. The results mix old and new code.
- Read each credit for "filed on time" or its own last day. Arkansas and Oklahoma both paid credits on late returns until a reviewer caught it.
- Look for the box or paper that an extension needs. Five states ask for it even when nothing was paid.
