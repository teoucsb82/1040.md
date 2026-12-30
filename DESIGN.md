# Design

**Goal:** someone with a basic return can have their own AI agent prepare it, and trust the numbers.

**How the work is split**

- The AI interviews, explains and looks things up.
- Python does the math, from data files that hold each year's amounts.
- The taxpayer checks, signs and files.

**Approaches considered**

| Approach | Why or why not |
|---|---|
| Skill plus tested scripts (chosen) | The same input always gives the same return, and it can be checked against official tables |
| Instructions only | The AI would do the arithmetic |
| Wrap OpenTaxSolver | Users would need a second program. It's used to cross-check the math instead |

**Decisions**

- **Stop when unsure.** Every screening question needs an explicit answer. Anything not handled ends the return with a reason, including credits the person might miss.
- **Social Security numbers stay out of the chat.** They're handwritten, or typed at a hidden prompt.
- **Law ships with the skill** so everyone gets the same text and it works offline. California's forms are downloaded and checksummed because their reuse terms weren't confirmed.
- **Values are printed onto the official PDFs** and the interactive fields removed, so the forms look the same everywhere.

**Not goals:** e-filing directly (the IRS only accepts returns through approved providers), tax planning, or replacing a professional on complicated returns.
