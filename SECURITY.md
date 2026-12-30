# Security and privacy

## What the code does, and how it's checked

The tests for these are in `tests/test_privacy.py` and `tests/test_import.py`. They run on every push to `main`.

- **No networking code, with one exception.** `setup_state.py` downloads blank state forms and instructions from that state's own site. The exact addresses are in `skills/do-my-taxes/data/2025/`, in each state's file, and a test fails if one isn't a government site. The corporate skill has `setup_california.py` for the same job. The tests read every other script in both skills and fail if one imports a networking or process module, or calls the downloader. This covers our scripts, not pypdf, reportlab or Python itself.
- **Private numbers in `return.json` or `company.json` stop the run.** `prepare.py` stops before doing any math if it finds a number shaped like a Social Security number, or an entry named like `ssn`, `routing` or `account`. It says where, and doesn't repeat the number. A bare 9-digit number in the ZIP code field is allowed.
- **Private numbers go only into the PDF.** Tests give `prepare.py` made-up Social Security and bank numbers, then check that they aren't in its messages, the CSV or the OpenTaxSolver file.
- **The transcript importer leaves out identity details.** It doesn't show or save the name, address, tracking number or masked Social Security number on an IRS transcript.
- **Files are readable only by you** on macOS and Linux (mode 0600 when they're created). Windows uses the folder's own permissions.

## What it can't do

- **Your AI provider sees whatever the AI sees.** That includes your chat, `return.json`, `prior-year.json`, and any document you share. Their privacy policy applies, not this file.
- **An AI could open a file without masking it first.** The skill tells it to use `redact.py`, but nothing forces it to. To be sure, cover the numbers yourself or type the amounts in.
- **`redact.py` can miss things.** It looks for number patterns. It doesn't mask names, addresses, birth dates or phone numbers, and it can't read scans or photos.
- **The finished PDF has your Social Security and bank numbers if you chose to print them.** So does a `private.json` file if you made one. Neither is encrypted. Don't share them with an AI, and delete `private.json` when you're done.
- **It doesn't protect a computer that's already compromised,** or files you sync or back up somewhere else.

## Report a problem

Please don't open a public issue for a security or privacy problem. Use GitHub's private reporting: open the repository's **Security** tab and choose **Report a vulnerability**. Use made-up data, never a real return, transcript or Social Security number.

A wrong tax number isn't a security problem. Open a normal issue for that.
