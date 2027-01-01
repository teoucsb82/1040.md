# Checking or amending a return that already exists

For "review these taxes", "did I miss anything", "did I do anything wrong" and "help me amend". Federal, tax year 2025 only. For any other year, explain the rules from the bundled sources, but the scripts can't check or amend it.

## What a check can and can't tell them

Say this before you start:

- It shows whether the return matches their documents and the rules this skill knows.
- It can't certify that a return is legal, find income nobody mentions, or prove a deduction.
- Nobody but the taxpayer has reviewed the result.

Describe differences as facts: "line 2b is $640 lower than your 1099-INT". Don't accuse anyone, and don't say a return is "clean" or "audit-proof".

**If something looks deliberate** (income hidden on purpose, made-up receipts or dependents), stop. Don't discuss the details or draft an explanation. Tell them to talk to a tax attorney before changing or filing anything, because a chat with an AI may not be confidential the way a talk with a lawyer is. Never help hide income or make records look better than they are.

## Check a return

1. Read the other return through `python3 scripts/redact.py RETURN.pdf`. Never open it directly.
2. Build `return.json` from the **documents**: W-2s, 1099s, 1098s and receipts. Follow the interview as if no return existed. Copying answers from the old return would only repeat its mistakes.
3. Run `python3 scripts/intake.py DOCUMENTS_FOLDER WORKING_FOLDER/return.json` and settle what it lists. Otherwise a misread document looks like a mistake on the old return. Then write the old return's lines to `filed.json`, in whole dollars. Read them back and get a yes.
4. Compare:

```bash
python3 scripts/filed.py WORKING_FOLDER/return.json WORKING_FOLDER/filed.json
python3 scripts/savings.py WORKING_FOLDER/return.json
```

5. Start with the first line that differs, since later ones follow from it. For each, find the document behind it. The old return may be right and `return.json` wrong, so check both.
6. Ask about what no document shows: cash or app income, crypto, foreign accounts, and whether each dependent and deduction can be proved. For each rule you mention, run `scripts/search.py` and name the source.
7. Suggest a free **Wage and Income Transcript** from irs.gov/account. It lists the W-2s and 1099s the IRS received. They download it, and you read it through `redact.py`. The importer only reads Tax Return Transcripts.

Finish with three short lists: matches, differences (with dollar amounts), and what you couldn't check. If the skill stops because something isn't covered, say the return can't be fully checked and why.

## filed.json

```json
{
  "tax_year": 2025,
  "lines": {"11a": 58000, "12e": 15750, "13a": 0, "13b": 0, "15": 42250, "18": 4835, "21": 0, "23": 0,
            "24": 4835, "25d": 5200, "26": 0, "27a": 0, "28": 0, "32": 0, "33": 5200, "34": 365},
  "amend": {
    "filed_on": "2026-03-10",
    "changed_since_filing": false,
    "applied_to_next_year": false,
    "paid": 0,
    "dependents": {"children": 0, "others": 0},
    "explanation": "I left out interest from a savings account, and I can itemize."
  }
}
```

- `lines`: Form 1040 line numbers. A check can use any of them. An amendment needs all of the ones above, with 0 for blanks.
- `amend`: only for an amended return.
- `filed_on`: the date they filed. `paid`: tax paid with the return or later, without penalties or interest.
- `changed_since_filing`: true if the IRS changed the return or it was amended before. Then `lines` must hold the changed figures, not the original ones. An IRS notice or account transcript shows them.
- Lines 29 and 31 are needed too, if they aren't blank. With line 31, add `schedule_3` to `amend`: lines 9 and 11 of the filed Schedule 3, such as `{"9": 0, "11": 862}`.
- `dependents`: how many were on the filed return. `children` lived with them more than half the year.
- `explanation`: what changed and why, in their words. It goes on the form, so read it back.

Never put a name, a Social Security number or an address in this file.

## Amend a return

1. Check it first, using the steps above. Know which lines change and why.
2. Tell them what it does to the tax **before** building anything, even when they'd owe more. If they owe, the IRS charges interest from the original due date, and may charge penalties. Form 1040-X leaves both out.
3. Check the deadline. For money back, it's generally 3 years after filing or 2 years after paying, whichever is later. A return filed early counts as filed on its due date.
4. Build it:

```bash
python3 scripts/prepare.py WORKING_FOLDER/return.json --amend WORKING_FOLDER/filed.json --out WORKING_FOLDER
```

That writes `2025-amended-packet.pdf`: a cover sheet, mailing steps, Form 1040-X, and the corrected Form 1040 with its schedules. A refund comes as a check, because direct deposit is only for e-filed amendments.

5. Ask them to compare column A with the return they filed, then follow the packet's steps.

**State returns** aren't in the packet. If the federal return changes, the state one may too. California uses a corrected Form 540 with the amended box checked, plus Schedule X.

**It stops** when part of the refund went to the next year's tax, the filed return had an adoption credit or unusual Schedule 3 payments, or the due date hasn't passed. A tax professional or IRS VITA (irs.gov/vita) can help with those.
