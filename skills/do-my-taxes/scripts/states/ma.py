"""Massachusetts, full-year residents: Form 1 with Schedules HC, DI, X, Y, B, C, D, CB and 62-WH."""
from datetime import date
from decimal import Decimal as D

from pypdf import PdfReader

import pdfkit
from common import InputError, Unsupported, dollars, flag, money
from engine import sale_row
from names import given, surname
from states.base import State, line_sheets, part_of, percent

KEY = "massachusetts"
WHO = {"taxpayer": "you", "spouse": "spouse"}
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
PLANS = ("private", "masshealth", "medicare", "military", "other_government")
NO_PENALTY = ("medicare", "military", "other_government")     # any of these at any time in the year, Schedule HC line 5
SCHEDULE_C = {"1a": "1", "1b": "2", "1": "3", "2": "4", "3": "5", "4": "6", "5": "7", "6": "8", "7": None, "8": "9", "9a": "10", "9b": "11", "10": "12", "11": "13", "12": "14", "13": "15", "14a": "16a", "14b": "16b",
              "15": "17", "16": "18", "17": "19", "18a": "20a", "18b": "20b", "19": "21", "20": "22", "21": "23", "22": "24a", "23": "24b", "24": "25", "25": "26", "26": "27b", "27": "28", "28": "29", "29": "30", "31": "31",
              "c1": "35", "c2": "36", "c4": "38", "c5": "39", "c6": "40", "c7": "41", "c8": "42"}       # {line here: line on the federal Schedule C}
LABELS = {
    "Form 1": {"a": "Federal total income", "b": "Federal adjusted gross income", "2a": "Personal exemption", "2b": "Dependents", "2c": "Age 65 or over", "2d": "Blindness", "2e": "Medical costs", "2f": "Adoption fees", "2g": "Total exemptions",
               "3": "Wages", "4": "Taxable pensions", "5": "Massachusetts bank interest", "6a": "Business income", "8a": "Unemployment", "9": "Other income", "10": "Total 5.0% income",
               "11a": "Your Social Security, Medicare and retirement", "11b": "Spouse's Social Security, Medicare and retirement", "14a": "Rent paid", "14": "Rental deduction", "15": "Other deductions", "16": "Total deductions",
               "17": "Income after deductions", "18": "Exemptions", "19": "Income after exemptions", "20": "Interest and dividends", "21": "Total taxable 5.0% income", "22": "Tax on 5.0% income", "23a_income": "8.5% income", "23a": "Tax on 8.5% income", "23": "Tax on Schedule B income",
               "24": "Tax on long-term gains", "28a": "Income tax", "28": "Total tax", "29": "Limited income credit", "32": "Tax after credits", "34": "Use tax", "37": "Total", "38a": "Withheld on W-2s", "38b": "Withheld on 1099s", "38": "Total withheld",
               "39": "Credit from last year", "40": "Estimated payments", "41": "Extension payment", "43a": "Children for the earned income credit", "43b": "Federal earned income credit", "43": "Earned income credit", "44": "Senior circuit breaker credit",
               "46a": "People for the family credit", "46": "Child and family tax credit", "48": "Refundable credits", "49": "Extra family leave withheld", "51": "Total payments and credits", "52": "Overpayment", "54": "Refund", "55": "Tax due"},
    "Schedule HC": {"2": "Federal adjusted gross income"},
    "Schedule X": {"2": "Taxable IRA payments", "4": "Fees and other income", "5": "Paid family and medical leave", "7": "Total other income"},
    "Schedule Y": {"8": "Health savings account", "9a": "Educator expenses", "9c": "Gifts to charity", "10": "Student loan interest", "11": "College tuition", "12": "Undergraduate loan interest", "13": "Pension from another state", "15": "Commuting",
                   "18a": "College savings", "19": "Total other deductions"},
    "Schedule B": {"1": "Interest", "2": "Dividends", "4": "Interest and dividends", "5": "Massachusetts bank interest", "6a": "Exempt interest and dividends", "7": "Subtotal", "9": "Taxable interest and dividends", "10": "Short-term gains",
                   "13a": "Short-term gains", "13c": "Short-term gains", "15": "Short-term gains", "16": "Short-term losses", "18": "Short-term losses from earlier years", "19a": "Short-term total", "19c": "Short-term total",
                   "20": "Short-term losses against interest and dividends", "21": "Short-term losses left", "22": "Short-term losses against long-term gains", "23": "Short-term losses for next year", "24": "Short-term gains",
                   "25": "Long-term losses against short-term gains", "26": "Short-term gains left", "28": "Short-term gains left", "29": "Interest and dividends", "30": "Short-term losses against interest and dividends", "31": "Subtotal",
                   "32": "Long-term losses against interest and dividends", "33": "Interest and dividends left", "34": "Short-term gains", "35": "Adjusted gross income on this schedule", "36": "Excess exemptions", "37": "Taxable income on this schedule",
                   "38": "Taxed at 5.0%", "39": "Taxed at 8.5%", "40": "Short-term losses for next year"},
    "Schedule D": {"1": "Gains reported to the IRS with their cost", "2": "Gains from federal line 9", "3": "Gains from federal line 10", "6": "Capital gain distributions", "8": "Losses from earlier years", "9": "Total", "11": "Massachusetts gains and losses",
                   "13": "Subtotal", "14": "Losses against gains", "15": "Subtotal", "16": "Losses against interest and dividends", "17": "Subtotal", "19": "Long-term gains", "20": "Excess exemptions", "21": "Taxable long-term gains", "22": "Tax", "23": "Losses for next year"},
    "Schedule CB": {"2": "Assessed value", "3": "Massachusetts adjusted gross income", "4": "Social Security", "5": "Pensions and IRA payments that weren't taxed", "6": "Other income", "7": "Total income", "8": "Exemptions", "9": "Qualifying income",
                    "10": "Property tax paid", "11": "Adjustments", "12": "Property tax left", "13": "Half of water and sewer", "14": "Total", "15": "10% of income", "16": "Over 10% of income", "17": "Credit",
                    "18a": "Rent paid", "18": "A quarter of the rent", "19": "10% of income", "20": "Over 10% of income", "21": "Credit"},
}
C_LABELS = {"1a": "Gross receipts", "1b": "Returns", "1": "Net receipts", "2": "Cost of goods sold", "3": "Gross profit", "4": "Other income", "5": "Gross income", "6": "Advertising", "8": "Car and truck", "9a": "Commissions", "9b": "Contract labor", "9": "Commissions and contract labor",
            "10": "Depletion", "11": "Depreciation", "12": "Employee benefits", "13": "Insurance", "14a": "Mortgage interest", "14b": "Other interest", "14": "Interest", "15": "Legal and professional", "16": "Office expense", "17": "Pension plans", "18a": "Vehicle and equipment rent",
            "18b": "Other rent", "18": "Rent", "19": "Repairs", "20": "Supplies", "21": "Taxes and licenses", "22": "Travel", "23": "Meals", "24": "Utilities", "25": "Wages", "26": "Other expenses", "27": "Total expenses", "28": "Tentative profit or loss", "29": "Home office",
            "31": "Profit or loss", "32": "Deductible loss", "34": "Profit", "35": "Total profit or loss", "37": "Net profit or loss",
            "c1": "Inventory at the start", "c2a": "Purchases", "c2": "Purchases", "c4": "Materials and supplies", "c5": "Other costs", "c6": "Total", "c7": "Inventory at the end", "c8": "Cost of goods sold"}


def tax(income, data):
    """Line 22. The printed table is worked out at the middle of each row, and a row is more than its first number and not more than its second."""
    table, rate = data["tax_table"], data["rates"]["income"]
    if income < table["no_tax_under"]:
        return 0
    if income > table["to"]:
        return percent(income, rate)
    return percent(D((income - 1) // table["row"] * table["row"]) + D(table["row"]) / 2, rate)


def gains(interest, up, down, before, long, data):
    """Schedules B and D, down to what's left before exemptions. interest is Schedule B line 9, up and down this year's short-term gains and losses,
    before the short-term losses from earlier years, and long is Schedule D line 13. The result has losses below zero, as the lines do."""
    most = data["loss_against_interest"]
    B = {"9": interest, "10": up, "13a": up, "13c": up, "15": up, "16": -down, "18": -before}
    S = {"13": long}
    B["19a"] = B["19c"] = total = up - down - before
    if total < 0:
        B["20"] = min(interest, -total, most)
        B["21"] = total + B["20"]
        if B["21"]:
            B["22"] = min(-B["21"], max(0, long))
            B["23"] = B["40"] = B["21"] + B["22"]
            S["14"] = B["22"]
    else:
        B["24"], B["25"] = total, min(total, max(0, -long))
        B["26"] = B["28"] = total - B["25"]
        S["14"] = B["25"]
    B["29"], B["30"] = interest, B.get("20", 0)
    B["31"] = interest - B["30"]
    if B.get("21") and long < 0 or long >= 0 and not S.get("14"):       # losses of both kinds, or a gain with nothing against it: straight to line 17
        S["17"] = long
    else:
        S["15"] = long - S.get("14", 0) if long > 0 else long + S.get("14", 0)
        if S["15"] < 0 and B["31"] > 0:
            B["32"] = S["16"] = min(max(0, min(interest, most) - B["30"]), -S["15"])
        S["17"] = S["15"] + S.get("16", 0)
    B["33"], B["34"] = B["31"] - B.get("32", 0), B.get("28", 0)
    B["35"] = B["33"] + B["34"]
    S["19"] = max(0, S["17"])
    if S["17"] < 0:
        S["23"] = S["17"]
    return B, S


def first_month(birthday, year):
    """The first month of the year someone needs health insurance. 13 means none. Turning 18 counts from the third month after the month of the birthday."""
    if birthday.year + 18 < year:
        return 1
    return birthday.month + 3 if birthday.year + 18 == year and birthday.month < 10 else 13


MAPS = {
    "form-1": {
        "first": "taxpayer's first name", "mi": "taxpayer's middle initial", "last": "taxpayer's last name", "ssn": "taxpayer's social security number", "sp_first": "Spouse's first name", "sp_mi": "Spouse's middle initial",
        "sp_last": "spouse's last name", "sp_ssn": "spouse's social security number", "street": "Mailing address (no. & street; apt./suite/postal box). If you have a foreign address, also complete line below",
        "city": "city or town", "state": "state", "zip": "zip", "minor": "taxpayer under age 18/Yes", "sp_minor": "spouse under age 18/Yes", "digital": "reporting digital assets (see instructions)/Yes",
        "a": "a Total federal income from U.S. Form 1040, line 9", "a_loss": "fill in box if line a is a loss/On", "b": "b Total federal income from U.S. Form 1040, line 11a", "b_loss": "fill in box if line b is a loss/On",
        "single": "line 1 filing status/Single", "mfj": "line 1 filing status/Married filing jointly", "hoh": "line 1 filing status/Head of household",
        "2a": "line 2a Personal exemptions. Single/Married filing separately ($4,400), Head of household ($6,800), Married filing jointly ($8,800)",
        "2b_count": "line 2b. Number of dependents (do not include yourself or your spouse). Enclose Schedule DI", "2b": "line 2b Total. Number of dependents multiplied by $1000",
        "2c_count": "total number of over age 65 or over before 2026", "2c_you": "line 2c taxpayer age 65 or over before 2026/Yes", "2c_spouse": "line 2c taxpayer's spouse age 65 or over before 2026/Yes",
        "2c": "line 2c Total. Number of age 65 or over before 2026 multiplied by $700", "2d_count": "total number taking blindness exemption", "2d_you": "line 2d taxpayer blindness exemption/Yes",
        "2d_spouse": "line 2d taxpayer's spouse blindness exemption/Yes", "2d": "line 2d Total. Number of blindness exemption multiplied by $2,200", "2e": "line 2e Medical or dental exemption amount from U.S. Schedule A, line 4",
        "2f": "line 2f Adoption exemption. see instructions", "2g": "line 2g. Total exemptions. Add lines 2a through 2f. Enter here and on line 18", "email": "taxpayer email address", "phone": "taxpayer phone number",
        "3": "line 3. Wages, salaries, tips and other employee compensation (from all Forms W-2)", "4": "line 4. Taxable pensions and annuities. Attach any Form(s) 1099-R with Massachusetts withholding. See instructions",
        "5": "line 5. Massachusetts bank interest", "6a": "line 6a. Business/profession income or loss. Enclose Schedule C", "6a_loss": "fill in box if line 6a is a loss/On",
        "8a": "line 8a. Unemployment compensation. See instructions", "9": "line 9. Other income from Schedule X, line 7. Enclose Schedule X; not less than 0",
        "10": "line 10. Total 5.0% income. Add lines 3 through 9. Be sure to subtract any losses in lines 6 or 7", "10_loss": "fill in box if line 10 is a loss/On",
        "11a": "line 11a. Amount you paid to Social Security, Medicare, Railroad, U.S. or Massachusetts retirement. Not more than $2,000",
        "11b": "line 11b. Amount spouse paid to Social Security, Medicare, Railroad, U.S. or Massachusetts retirement. Not more than $2,000", "14a": "line 14a. Enter the total qualified rent paid in 2025 in the box",
        "14": "line 14 rental deduction. line 14a divided by 2", "15": "line 15. Other deductions from Schedule Y, line 19. Enclose Schedule Y", "16": "line 16. Total deductions. Add lines 11 through 15",
        "17": "line 17. 5.0% Income after deductions. Subtract line 16 from line 10. Not less than 0", "18": "line 18. Total exemption amount (from line 2g)",
        "19": "line 19. 5.0% Income After Exemptions. Subtract line 18 from line 17. Not less than 0. If line 17 is less than line 18, see instructions",
        "20": "line 20. Interest And Dividend Income (from Schedule B, line 38). Not less than 0. Enclose Schedule B", "21": "line 21. Total Taxable 5.0% Income. Add lines 19 and 20",
        "22": "line 22. Tax On 5.0% Income (from tax table). If line 21 is more than $24,000, multiply by .05", "23a_income": "line 23a.  8.5% Income From Schedule B (see instructions). Not less than 0. Enclose Schedule B",
        "23a": "line 23a multiplied by .085", "23": "line 23. Total Tax On Income From Schedule B. Add lines 23a and 23b",
        "24": "line 24. Tax On Long-Term Capital Gains (from Schedule D, line 22). Not less than 0. Enclose Schedule D",
        "excess": "line 24 excess exemption. If excess exemptions were used in calculating lines 20, 23 or 24, fill in oval and see instructions/Yes",
        "nts": "line 27. If you qualify for No Tax Status, fill in oval and enter 0 in line 28 (from worksheet)/Yes", "28a": "line 28a. Income tax. Add lines 22 through 26", "28": "line 28. Total tax. Add lines 28a and 28b",
        "29": "line 29. Limited Income Credit (from worksheet)", "32": "line 32. Income Tax After Credits. Subtract total of lines 29 through 31 from line 28. Not less than 0",
        "34": "line 34. Use tax due on Internet, mail order and other out-of-state purchases (from worksheet)", "37": "line 37. Income Tax After Credits, Contributions, Use Tax And Hc Penalty. Add lines 32 through 36",
        "38a": "Line 38a. Massachusetts income tax withheld from Form(s) W-2", "38b": "Line 38b. Massachusetts income tax withheld from Form(s) 1099. Enclose Schedule 62-WH. See instructions",
        "38": "Line 38. Total Massachusetts income tax withheld. Add lines 38a through 38c", "39": "line 39. 2024 overpayment applied to your 2025 estimated tax (from 2024 Form 1, line 52 or Form 1-NR/PY, line 56.)",
        "40": "Line 40. 2025 Massachusetts estimated tax payments. Do not include line 39 amount", "41": "line 41. Payments made with extension", "43a": "line 43a. number of qualifying children for earned income credit",
        "43b": "line 43b. Amount of earned income credit from U.S. return", "43c": "line 43c. percentage of federal earned income credit allowed. see instructions", "43": "line 43. line 43b multiplied by percentage in line 43c",
        "44": "line 44. Senior Circuit Breaker Credit. Enclose Schedule CB", "46a": "line 46a. enter number of dependents for child and family tax credit",
        "46b": "line 46b. amount of child and family tax credit. see instructions", "46": "line 46. child and family tax credit. multiply line 46a by line 46b", "48": "line 48. Total Refundable Credits. Add lines 43 through 47",
        "49": "line 49. Excess Paid Family Leave withholding. See instructions", "51": "line 51. Total. Add lines 38 through 42 and lines 48 through 50",
        "52": "line 52. Overpayment. If line 37 is smaller than line 51, subtract line 37 from line 51. If line 37 is larger than line 51, go to line 55. If line 37 and line 51 are equal, enter 0 in line 54",
        "54": "line 54. This Is Your Refund. Subtract line 53 from line 52. Mail to: Massachusetts DOR, PO Box 7000, Boston, MA 02204", "checking": "direct deposit/Checking", "savings": "direct deposit/Savings",
        "routing": "Direct deposit of refund. Routing number (first two digits must be 01 to 12 or 21 to 32)", "account": "Direct deposit of refund. Account number",
        "55": "line 55. Tax Due. Subtract line 51 from line 37. Pay in full online at mass.gov/masstaxconnect",
    },
    "schedule-hc": {
        "first": "Taxpayer's First Name", "mi": "Taxpayer's Middle Initial", "last": "Taxpayer's Last Name", "ssn": "Taxpayer's Social Security Number", "1a": "Line 1a. Date of Birth", "1b": "Line 1b. Spouse’s date of birth",
        "1c": "line 1c. Family size. See instructions", "2": "Line 2. Federal adjusted gross income (required information; from U.S. Form 1040, line 11a). If married filing separately, see instructions",
        "2_loss": "fill in box if line 2 is a loss/On",
        "you_full": "3a. Indicate the time period that you were enrolled in a Minimum Creditable Coverage (MCC) health insurance plan(s). See Form MA 1099-HC from your insurer or Schedule HC instructions/Full-year MCC",
        "you_part": "3a. Indicate the time period that you were enrolled in a Minimum Creditable Coverage (MCC) health insurance plan(s). See Form MA 1099-HC from your insurer or Schedule HC instructions/Part-year MCC",
        "you_none": "3a. Indicate the time period that you were enrolled in a Minimum Creditable Coverage (MCC) health insurance plan(s). See Form MA 1099-HC from your insurer or Schedule HC instructions/No",
        "spouse_full": "3b. Indicate the time period that your spouse was enrolled in a Minimum Creditable Coverage (MCC) health insurance plan(s). See Form MA 1099-HC from your insurer or Schedule HC instructions/Full-year MCC",
        "spouse_part": "3b. Indicate the time period that your spouse was enrolled in a Minimum Creditable Coverage (MCC) health insurance plan(s). See Form MA 1099-HC from your insurer or Schedule HC instructions/Part-year MCC",
        "spouse_none": "3b. Indicate the time period that your spouse was enrolled in a Minimum Creditable Coverage (MCC) health insurance plan(s). See Form MA 1099-HC from your insurer or Schedule HC instructions/No",
        "you_private": "4a. Private insurance including ConnectorCare/You", "you_masshealth": "4b. MassHealth. Fill in oval(s) and go to line 5/You",
        "you_medicare": "4c. Medicare (including a replacement or supplemental plan). Fill in oval(s) and go to line 5/You",
        "you_military": "4d. U.S. military (including Veteran’s Administration and Tri-Care). Fill in oval(s) and go to line 5/You",
        "you_other_government": "4e. Other program. Enter program name(s) only in lines 4f and/or 4g below (see instructions)/You", "spouse_private": "4a. Spouse Private insurance including ConnectorCare/Spouse",
        "spouse_masshealth": "4b. Spouse MassHealth. Fill in oval(s) and go to line 5/Spouse", "spouse_medicare": "4c. Spouse Medicare (including a replacement or supplemental plan). Fill in oval(s) and go to line 5/Spouse",
        "spouse_military": "4d. Spouse U.S. military (including Veteran’s Administration and Tri-Care). Fill in oval(s) and go to line 5/Spouse",
        "spouse_other_government": "4e. Spouse Other program. Enter program name(s) only in lines 4f and/or 4g below (see instructions)/Spouse",
        "you_name1": "4f line 1. Name of private insurance company, administrator or other government program (from box 1 of form ma 1099-hc)",
        "you_name2": "4f Line 2. Name of second private insurance company, administrator or other government program if necessary (from box 1 of form ma 1099-hc)",
        "spouse_name1": "4g Line 1. Name of private insurance company, administrator or other government program for spouse (from box 1 of form ma 1099-hc)",
        "spouse_name2": "4g Line 2. Name of second private insurance company, administrator or other government program if necessary for spouse (from box 1 of form ma 1099-hc)",
        "poor_yes": "6 Was your income in 2025 at or below 150% of the federal poverty level?/Yes", "poor_no": "6 Was your income in 2025 at or below 150% of the federal poverty level?/No",
        "you_1": "Fill in if you had coverage for the month of January/Yes", "you_2": "Fill in if you had coverage for the month of February/Yes", "you_3": "Fill in if you had coverage for the month of March/Yes",
        "you_4": "Fill in if you had coverage for the month of April/Yes", "you_5": "Fill in if you had coverage for the month of May/Yes", "you_6": "Fill in if you had coverage for the month of June/Yes",
        "you_7": "Fill in if you had coverage for the month of July/Yes", "you_8": "Fill in if you had coverage for the month of August/Yes", "you_9": "Fill in if you had coverage for the month of September/Yes",
        "you_10": "Fill in if you had coverage for the month of October/Yes", "you_11": "Fill in if you had coverage for the month of November/Yes", "you_12": "Fill in if you had coverage for the month of December/Yes",
        "spouse_1": "Fill in if your spouse had coverage for the month of January/Yes", "spouse_2": "Fill in if your spouse had coverage for the month of February/Yes",
        "spouse_3": "Fill in if your Spouse had coverage for the month of March/Yes", "spouse_4": "Fill in if your Spouse had coverage for the month of April/Yes",
        "spouse_5": "Fill in if your Spouse had coverage for the month of May/Yes", "spouse_6": "Fill in if your Spouse had coverage for the month of June/Yes",
        "spouse_7": "Fill in if your Spouse had coverage for the month of July/Yes", "spouse_8": "Fill in if your Spouse had coverage for the month of August/Yes",
        "spouse_9": "Fill in if your Spouse had coverage for the month of September/Yes", "spouse_10": "Fill in if your Spouse had coverage for the month of October/Yes",
        "spouse_11": "Fill in if your Spouse had coverage for the month of November/Yes", "spouse_12": "Fill in if your Spouse had coverage for the month of December/Yes",
    },
    "schedule-di": {
        "ssn": "social security number", "1_first": "First Name #1", "1_mi": "Middle Initial #1", "1_last": "Last Name #1", "1_ssn": "Social Security Number #1",
        "1_eitc": "is dependent a qualifying child for earned income credit? #1/Yes", "1_relationship": "relationship to taxpayer #1", "1_dob": "date of birth #1", "1_disabled": "is dependent disabled? #1/Yes",
        "2_first": "First Name #2", "2_mi": "Middle Initial #2", "2_last": "Last Name #2", "2_ssn": "Social Security Number #2", "2_eitc": "is dependent a qualifying child for earned income credit? #2/Yes",
        "2_relationship": "relationship to taxpayer #2", "2_dob": "date of birth #2", "2_disabled": "is dependent disabled? #2/Yes", "3_first": "First Name #3", "3_mi": "Middle Initial #3", "3_last": "Last Name #3",
        "3_ssn": "Social Security Number #3", "3_eitc": "is dependent a qualifying child for earned income credit? #3/Yes", "3_relationship": "relationship to taxpayer #3", "3_dob": "date of birth #3",
        "3_disabled": "is dependent disabled? #3/Yes", "4_first": "First Name #4", "4_mi": "Middle Initial #4", "4_last": "Last Name #4", "4_ssn": "Social Security Number #4",
        "4_eitc": "is dependent a qualifying child for earned income credit? #4/Yes", "4_relationship": "relationship to taxpayer #4", "4_dob": "date of birth #4", "4_disabled": "is dependent disabled? #4/Yes",
        "5_first": "First Name #5", "5_mi": "Middle Initial #5", "5_last": "Last Name #5", "5_ssn": "Social Security Number #5", "5_eitc": "is dependent a qualifying child for earned income credit? #5/Yes",
        "5_relationship": "relationship to taxpayer #5", "5_dob": "date of birth #5", "5_disabled": "is dependent disabled? #5/Yes", "6_first": "First Name #6", "6_mi": "Middle Initial #6", "6_last": "Last Name #6",
        "6_ssn": "Social Security Number #6", "6_eitc": "is dependent a qualifying child for earned income credit? #6/Yes", "6_relationship": "relationship to taxpayer #6", "6_dob": "date of birth #6",
        "6_disabled": "is dependent disabled? #6/Yes", "7_first": "First Name #7", "7_mi": "Middle Initial #7", "7_last": "Last Name #7", "7_ssn": "Social Security Number #7",
        "7_eitc": "is dependent a qualifying child for earned income credit? #7/Yes", "7_relationship": "relationship to taxpayer #7", "7_dob": "date of birth #7", "7_disabled": "is dependent disabled? #7/Yes",
        "8_first": "First Name #8", "8_mi": "Middle Initial #8", "8_last": "Last Name #8", "8_ssn": "Social Security Number #8", "8_eitc": "is dependent a qualifying child for earned income credit? #8/Yes",
        "8_relationship": "relationship to taxpayer #8", "8_dob": "date of birth #8", "8_disabled": "is dependent disabled? #8/Yes", "9_first": "First Name #9", "9_mi": "Middle Initial #9", "9_last": "Last Name #9",
        "9_ssn": "Social Security Number #9", "9_eitc": "is dependent a qualifying child for earned income credit? #9/Yes", "9_relationship": "relationship to taxpayer #9", "9_dob": "date of birth #9",
        "9_disabled": "is dependent disabled? #9/Yes", "10_first": "First Name #10", "10_mi": "Middle Initial #10", "10_last": "Last Name #10", "10_ssn": "Social Security Number #10",
        "10_eitc": "is dependent a qualifying child for earned income credit? #10/Yes", "10_relationship": "relationship to taxpayer #10", "10_dob": "date of birth #10", "10_disabled": "is dependent disabled? #10/Yes",
    },
    "schedule-x": {
        "first": "First Name", "mi": "Middle Initial", "last": "Last Name", "ssn": "Social Security Number", "2": "Line 2. Taxable IRA/Keogh and Roth IRA conversion distributions (from worksheet",
        "4": "Line 4. Fees and other 5.0% income. See instructions. Not less than 0", "5": "Line 5. PFML taxable distributions. See instructions", "7": "Line 7. Total other 5.0% income. Add lines 1 through 6. Not less than 0. Enter here and on Form 1,line 9 or Form 1-NR/PY, line 11",
    },
    "schedule-y": {
        "first": "First Name", "mi": "Middle Initial", "last": "Last Name", "ssn": "Social Security Number", "8": "Line 8", "9a": "Line 9a", "9c": "Line 9c", "10": "Line 10", "11": "Line 11", "12": "Line 12", "13": "Line 13",
        "15": "Line 15", "18a": "Line 18a", "19": "Line 19",
    },
    "schedule-b": {
        "first": "First Name", "mi": "Middle Initial", "last": "Last Name", "ssn": "Social Security Number", "1": "Line 1", "2": "Line 2", "4": "Line 4", "5": "Line 5", "6a": "Line 6a", "7": "Line 7", "9": "Line 9",
        "10": "Line 10", "13a": "Line 13a", "13c": "Line 13c", "15": "Line 15", "16": "Line 16", "18": "Line 18", "16_loss": "Line 16 Checkbox/On", "18_loss": "Line 18 Checkbox/On", "19a": "Line 19a", "19c": "Line 19c",
        "21": "Line 21", "22": "Line 22", "23": "Line 23", "24": "Line 24", "25": "Line 25", "26": "Line 26", "28": "Line 28", "29": "Line 29", "31": "Line 31", "33": "Line 33", "34": "Line 34", "35": "Line 35", "37": "Line 37",
        "38": "Line 38", "39": "Line 39", "40": "Line 40", "20": "Line 20", "30": "Line 30", "32": "Line 32", "36": "Line 36", "19a_loss": "Line 19a Checkbox/On", "19c_loss": "Line 19c Checkbox/On",
        "21_loss": "Line 21 Checkbox/On", "23_loss": "Line 23 Checkbox/On", "40_loss": "Line 40 Checkbox/On",
    },
    "schedule-d": {
        "first": "First Name", "mi": "Middle Initial", "last": "Last Name", "ssn": "Social Security Number", "1": "Line 1. Enter amounts from U.S. Schedule D, lines 8a and 8b, column h. See instructions",
        "2": "Line 2. Enter amount from U.S. Schedule D, line 9, column h. See instructions", "3": "Line 3. Enter amount from U.S. Schedule D, line 10, column h. See instructions",
        "6": "Line 6. Enter amount from U.S. Schedule D, line 13, column h. If U.S. Schedule D not filed, enter he amount from U.S. Form 1040, line 7a. See instructions",
        "8": "Line 8. Massachusetts carryover losses from prior years (from 2024 Schedule D, line 23)", "9": "Line 9. Combine lines 1 through 8",
        "11": "Line 11. Massachusetts capital gains and losses. Subtract line 10c from line 9. See instructions", "13": "Line 13. Subtotal. Subtract line 12 from line 11. See instructions",
        "14": "Line 14. Capital losses applied against capital gains. See instructions",
        "15": "Line 15. Subtotal. If line 13 is greater than 0, subtract line 14 from line 13. If line 13 is less than 0, combine lines 13 and 14. If line 15 is a loss, see instructions",
        "16": "Line 16. Long-term capital losses applied against interest and dividends (from worksheet). Not more than $2,000", "17": "Line 17. Subtotal. Combine line 15 and line 16. See instructions",
        "19": "Line 19. Subtotal. Subtract line 18 from line 17. Not less than 0", "21": "Line 21. Taxable long-term capital gains. Subtract line 20 from line 19. Not less than 0",
        "22": "Line 22. Tax on long-term capital gains. Multiply line 21 by .05 and enter the result here and in Form 1, line 24 or Form 1-NR/PY, line 28. Note: If choosing the optional 5.85% tax rate, multiply line 21 by .0585",
        "23": "line 23. Massachusetts available losses for carryover. Enter the amount from Schedule D, line 17, only if it is a loss",
        "20": "Line 20. Excess exemptions (from worksheet), only if single, head of household or married filing jointly", "1_loss": "line 1. If A Loss, Mark An X In Box/On", "2_loss": "line 2. If A Loss, Mark An X In Box/On",
        "3_loss": "line 3. If A Loss, Mark An X In Box/On", "8_loss": "line 8. If A Loss, Mark An X In Box/On", "9_loss": "line 9. If A Loss, Mark An X In Box/On", "11_loss": "line 11. If A Loss, Mark An X In Box/On",
        "13_loss": "line 13. If A Loss, Mark An X In Box/On", "15_loss": "line 15. If A Loss, Mark An X In Box/On", "17_loss": "line 17. If A Loss, Mark An X In Box/On", "23_loss": "line 23. If A Loss, Mark An X In Box/On",
    },
    "schedule-c": {
        "first": "First Name", "mi": "Middle Initial", "last": "Last Name", "ssn": "SOCIAL SECURITY NUMBER OF PROPRIETOR", "name": "Business Name", "ein": "Employee Identification Number(if any)",
        "what": "MAIN BUSINESS OR PROFESSION, INCLUDING PRODUCT OR SERVICE", "code": "PRINCIPAL BUSINESS CODE (from U.S. Schedule C)",
        "street": "MAILING ADDRESS (no. & street; apt./suite/postal box). If you have a foreign address, also complete line below", "city": "CITY/TOWN", "state": "STATE", "zip": "ZIP",
        "employees": "ENTER THE NUMBER OF EMPLOYEES", "cash": "Fill in accounting method/Cash", "active": "Checkbox1/Yes", "new": "Checkbox2/Yes", "pays": "Checkbox3/Yes", "1a": "Line 1 a. Gross receipts or sales",
        "1b": "b. Returns and allowances", "1": "a - b = Line 1", "1_loss": "Line 1. If showing a loss, mark an X in box at left/On", "2": "Line 2 Cost of goods sold and/or operations (Schedule C-1, line 8)",
        "3": "Line 3 Gross profit. Subtract line 2 from line 1", "3_loss": "Line 3. If showing a loss, mark an X in box at left/On", "4": "Line 4. If showing a loss, mark an X in box at left",
        "5": "Line 5. Gross income. Add line 3 and line 4", "5_loss": "Line 5. If showing a loss, mark an X in box at left/On", "6": "Line 6. Advertising", "7": "Line 7. Bad debts from sales or services",
        "8": "Line 8. Car and truck expenses", "9a": "Line 9 a. Commissions and fees", "9b": "Line 9. b. Contract Labor", "9": "a + b = Line 9", "10": "Line 10.  Depletion",
        "11": "Line 11. Depreciation and Section 179 deduction", "12": "Line 12 Employee benefit programs (other than in line 17)", "13": "Line 13 Insurance (other than health)",
        "14a": "14a. Mortgage interest paid to financial institutions", "14b": "14b. Other interest", "14": "a + b = Line 14", "15": "Line 15. Legal and professional services", "16": "LIne 16. Office expense",
        "17": "Line 17. Pension and profit-sharing plans", "18a": "Line 18a. Vehicles, machinery and equipment", "18b": "Line 18b Other business property", "18": "Line 18a + 18b = Line 18",
        "19": "Line 19. Repairs and maintenance", "20": "Line 20. Supplies (not included on Schedule C-1)", "21": "Line 21 Taxes and licenses", "22": "Line 22 Travel",
        "23": "Line 23 Deductible meals. See instructions for appropriate percentage subject to limitations", "24": "Line 24 Utilities", "25": "Line 25 Wages (before U.S. jobs credit)", "26": "Line 26 Other expenses",
        "27": "Line 27 Total expenses. Add lines 6 through 26", "28": "Line 28 Tentative profit or loss. Subtract line 27 from line 5", "28_loss": "Line 28. If showing a loss, mark an X in box at left/On",
        "29": "Line 29 Expenses for business use of your home", "31": "LIne 31 Profit or loss. Subtract total of line 29 and 30 from line 28. If a profit enter here and on line 34",
        "31_loss": "Line 31. If showing a loss, mark an X in box at left/On", "32": "Line 32 Deductible loss. If you have a loss on line 31 it may be limited. See line 33",
        "32_loss": "Line 32. If showing a loss, mark an X in box at left/On",
        "33a": "line 33. Fill in the oval that describes your investment in this activity. If you filled in 33a enter the loss on line 32 and go to line 35. If you filled in 33b, see instructions for line 32 entry and go to line 35/33a. All investment at risk.",
        "34": "Line 34 Profit from line 31", "35": "Line 35 Total profit or loss. Combine lines 32 and 34", "35_loss": "Line 35. If showing a loss, mark an X in box at left/On",
        "37": "Line 37 Net profit or loss. Combine line 35 and 36. Enter here and on Form 1, line 6a or Form 1 NR/PY, line 8a", "37_loss": "Line 37. If showing a loss, mark an X in box at left/On",
        "ssn2": "SOCIAL SECURITY NUMBER", "cost_method": "method used to value closing inventory/Cost", "c1": "Line 1 Inventory at beginning of year", "c2": "a - b = Line 2",
        "c3": "Line 3 Cost of labor (do not include salary paid to yourself)", "c4": "Line 4 Materials and supplies", "c5": "Line 5 Other costs (enclose statement)", "c6": "Line 6 Add lines 1 through 5",
        "c7": "Line 7 Inventory at end of year", "c8": "Line 8 Cost of goods sold and/or operations. Subtract line 7 from line 6. Enter here and on Schedule C, line 2", "c2a": "Line 2a. Purchases",
    },
    "schedule-cb": {
        "first": "First Name", "mi": "Middle Initial", "last": "Last Name", "ssn": "Social Security Number", "street": "Address of Principal Residence in Massachusetts (DO NOT ENTER PO BOX)", "city": "City/Town",
        "state": "State", "zip": "Zip Code", "own": "Living quarters status during  2025:/homeowner", "rent": "Living quarters status during  2025:/renter",
        "multi": "Living quarters status during  2025:/multi-use or multi-family property", "acre": "Living quarters status during  2025:/land exceeds one acre (see instructions)", "2": "line2", "18a": "line18a",
        "landlord": "Landlord's name and address", "17": "line17", "21": "line21", "3": "line3", "4": "line4", "5": "line5", "6": "line6", "7": "line7", "8": "line8", "9": "line9", "10": "line10", "11": "line11", "12": "line12",
        "13": "line13", "14": "line14", "15": "line15", "16": "line16", "18": "line18", "19": "line19", "20": "line20", "w1": "1. Enter your total 5.0% income from Form 1, line 10 or Form 1-NR/PY, line 12. Not less than 0*",
        "w2": "2. Enter the total of Schedule Y, lines 2 through 9b and line 10", "w3": "3 Subtract line 2 from line 1 Not less than 0", "w6": "6 Add lines 3 through 5. Not less than 0",
        "w7": "7. Enter the amount from Schedule B, line 9. If there is no entry in Schedule B, line 9, enter the amount from Form 1, line 20 or Form 1NRPY line 24", "w8": "8 Enter the amounts from Schedule B line 6a and 6b",
        "w9": "9 Add lines 7 and 8", "w10": "10 Enter the amount from Schedule B line 15", "w11": "11 Add lines 9 and 10",
        "w12": "12. Enter any gains (not including any losses) included in U.S. Schedule D, lines 8a and 8b, col. h", "w13": "13. Enter any gains (not including losses) included in US. Schedule D. line 9, col. h",
        "w14": "14. Enter any gains (not including any losses) included in U.S. Schedule D, line 10 col h",
        "w17": "17. Enter any gains included in U.S. Schedule D, line 13, col. h. If U.S. Schedule D not filed, enter the amount U.S. Form 1040, from line 7a", "w18": "18 Add lines 12 through 17",
        "w20": "20. Add line 6, 11, 18 and 19. Enter the result here and on Schedule CB, line 3", "t4": "4. Add lines 1 through 3. Enter result here and on Schedule CB, line 11",
    },
    "schedule-62-wh": {
        "name": "Name(s) as shown on return", "ssn": "Identification number", "p1": "Part 1, line 1a Payer name", "h1": "Part 1, line 1c Massachusetts personal income tax withheld", "p2": "Part 1, line 2a Payer name",
        "h2": "Part 1, line 2c Massachusetts personal income tax withheld", "p3": "Part 1, line 3a Payer name", "h3": "Part 1, line 3c Massachusetts personal income tax withheld", "p4": "Part 1, line 4a Payer name",
        "h4": "Part 1, line 4c Massachusetts personal income tax withheld",
        "5": "Part 1, line 5 Total Massachusetts personal income tax withheld from Form(s) 1099, or Form(s) PWH-WA. Add all amounts in column c and enter here. See instructions", "p5": "1b Payer name",
        "h5": "1d Massachusetts personal income tax withheld", "p6": "2b Payer name", "h6": "2d Massachusetts personal income tax withheld", "p7": "3b Payer name", "h7": "3d Massachusetts personal income tax withheld",
        "p8": "4b Payer name", "h8": "4d Massachusetts personal income tax withheld", "p9": "5b Payer name", "h9": "5d Massachusetts personal income tax withheld", "p10": "6b Payer name",
        "h10": "6d Massachusetts personal income tax withheld", "p11": "7b Payer name", "h11": "7d Massachusetts personal income tax withheld", "p12": "8b Payer name", "h12": "8d Massachusetts personal income tax withheld",
        "p13": "9b Payer name", "h13": "9d Massachusetts personal income tax withheld", "p14": "10b Payer name", "h14": "10d Massachusetts personal income tax withheld", "p15": "11b Payer name",
        "h15": "11d Massachusetts personal income tax withheld", "p16": "12b Payer name", "h16": "12d Massachusetts personal income tax withheld", "p17": "13b Payer name", "h17": "13d Massachusetts personal income tax withheld",
        "p18": "14b Payer name", "h18": "14d Massachusetts personal income tax withheld", "15a": "15a Total Massachusetts personal income tax withheld from Form(s) 1099, or Form(s) PWH-WA. Add to Part 1, Line 5",
    },
}


def is_minor(p, year):
    """Under 18 on January 1 after the year."""
    b = p["_born"]
    return (year + 1 - b.year, 1, 1) < (18, b.month, b.day)


class Massachusetts(State):
    CODE, NAME, KEY, AGENCY = "MA", "Massachusetts", KEY, "Massachusetts Department of Revenue"
    MAPS = MAPS
    FULL_NAMES = True
    WANTS_EMPLOYER_IDS = False
    OPTIONAL = ("extension_payment",)

    # ------------------------------------------------ income

    def bank_interest(self, fd):
        """Interest from banks in Massachusetts, exact. It goes on Form 1 and the rest on Schedule B."""
        total = D(0)
        for i, x in enumerate(fd["interest"], 1):
            rest = money(x.get("amount")) - money(x.get("us_treasury"))
            if rest and flag(x, "massachusetts_bank", f"interest #{i}"):
                total += rest
        return total

    def wage_line(self, fd):
        total = D(0)
        for i, (w, here, _) in enumerate(self.w2s(fd), 1):
            box1 = money(w["box1"])
            if any(r.get("state") == self.CODE for r in w.get("state") or []):
                if here < box1:
                    raise Unsupported(f"W-2 #{i}: the Massachusetts wages in box 16 are less than box 1. A full-year resident is usually taxed on all of it. Check box 16, or ask the employer why it's lower.")
                total += here
            else:
                total += box1
        return dollars(total)

    def retirement(self, ret, fd, q, year):
        """(pensions taxed on Form 1, the part from another state that comes off, IRA payments taxed on Schedule X, what the 1099-Rs paid that isn't taxed)."""
        taxed, off, by_ira = 0, D(0), {}
        for x, name, part in self.taxed_retirement(ret, fd["f1040"]):
            if x["kind"] == "ira":
                by_ira[x["owner"]] = by_ira.get(x["owner"], 0) + part
                continue
            kind = x.get("massachusetts_kind")
            if kind not in ("exempt", "other_state", "other"):
                raise InputError(f"{name}: massachusetts_kind is missing. Use exempt for a Massachusetts, federal or military pension the state doesn't tax, or railroad retirement, other_state for a government pension from another state, or other.")
            if kind == "exempt":
                continue
            if "railroad retirement" in str(x.get("payer") or "").lower():
                raise InputError(f"{name}: states can't tax railroad retirement (45 USC 231m), so its massachusetts_kind is exempt.")
            paid = dollars(money(x["box1"])) - dollars(money(x.get("rolled_over"))) - dollars(money(x.get("charity_direct")))
            back = dollars(part_of(x, "massachusetts_already_taxed", name, D(10) ** 9, "It's what they paid into this pension that Massachusetts already taxed, including any part the federal return leaves out, less what came back in earlier years. It's 0 for most people."))
            part = min(part, max(0, paid - back))
            taxed += part
            if kind == "other_state":
                off += part_of(x, "massachusetts_deduction", name, max(D(part), min(money(x["box2a"]), part + D("0.5"))), "It's the part that state wouldn't tax if it were a Massachusetts government pension.")
        gifts, paid = {}, 0
        for x in ret["retirement_income"]:
            gift = dollars(money(x.get("charity_direct")))
            if gift:
                gifts[x["owner"]] = gifts.get(x["owner"], 0) + gift
            paid += dollars(money(x["box1"])) - dollars(money(x.get("rolled_over"))) if str(x.get("code")).upper() != "G" else 0
        ira = 0
        owners = [who for who in fd["people"] if by_ira.get(who, 0) + gifts.get(who, 0)]
        if owners:
            before = self.by_person(q, "ira_already_taxed", fd["people"], "It's what they put into traditional IRAs that Massachusetts already taxed, less all IRA payments from earlier years. Massachusetts gives no deduction for IRA contributions, so that part comes back tax-free.")
            for who in owners:
                ira += max(0, max(0, by_ira.get(who, 0) + gifts.get(who, 0) - before.get(who, 0)) - gifts.get(who, 0))
        return taxed, min(taxed, dollars(off)), ira, paid - taxed - ira

    # ------------------------------------------------ deductions

    def schedule_y(self, ret, fd, q, data, couple, pension_off):
        s1, sa, Y = fd["s1"] or {}, fd["sa"], {}
        Y["8"], Y["9a"] = s1.get("13", 0), s1.get("11", 0)
        gifts = sa["14"]
        if sa.get("12"):
            goods = self.amount(q, "charity_household_goods", "It's the part of their noncash gifts that was used clothing or household goods. Massachusetts doesn't count it.")
            if goods > sa["12"]:
                raise InputError(f"{KEY}.charity_household_goods is more than all the noncash gifts.")
            gifts = max(0, gifts - goods)
        Y["9c"] = gifts
        college = self.amount(q, "undergraduate_loan_interest", "It's interest they paid on student loans for a two-year or four-year college.")
        paid = dollars(money((ret.get("adjustments") or {}).get("student_loan_interest")))
        if college > paid > 0:
            raise InputError(f"{KEY}.undergraduate_loan_interest is more than all their student loan interest.")
        Y["10"] = s1.get("21", 0)
        Y["12"] = college - max(0, Y["10"] - max(0, paid - college))        # line 10 covers other loans first, so the same interest never counts twice
        Y["13"] = pension_off
        rule = data["commuting"]
        spent = self.by_person(q, "commuting", fd["people"], "It's what each person paid for E-ZPass tolls, MBTA and regional transit fares, commuter boats, bikeshare and bikes, less anything paid back.")
        Y["15"] = sum(min(rule["most"], max(0, x - rule["floor"])) for x in spent.values())
        Y["18a"] = min(self.amount(q, "college_savings", "It's what they put into a Massachusetts 529 plan, the U.Fund or the U.Plan."), data["college_savings"]["mfj" if couple else "other"])
        return Y

    # ------------------------------------------------ credits

    def family_credit(self, fd, q, data):
        """How many people count for line 46a."""
        names = q.get("cannot_care_for_self")
        firsts = [d["first"] for d in fd["deps"]]
        if not isinstance(names, list):
            raise InputError(f"{KEY}.cannot_care_for_self is missing. List the first name of each dependent who lives with them and can't care for themselves, and \"spouse\" if that's the spouse. Use [] if nobody.")
        allowed = firsts + ["spouse"] * ("spouse" in fd["people"])
        if set(names) - set(allowed):
            raise InputError(f"{KEY}.cannot_care_for_self can only list {', '.join(allowed) or 'dependents, and there are none'}.")
        rule, end = data["family_credit"], date(data["year"], 12, 31)

        def age(d):
            return end.year - d["_born"].year
        return sum(age(d) < rule["under_age"] or age(d) >= rule["from_age"] or bool(d.get("disabled")) or d["first"] in names for d in fd["deps"]) + ("spouse" in names)

    def family_leave(self, fd, q, data):
        """Line 49: Paid Family and Medical Leave taken by two or more employers, over the most for one person."""
        rule, out = data["family_leave"], 0
        pay = {}
        for w in fd["w2s"]:
            pay.setdefault(w["owner"], []).append((w["employer"], max(money(w["box3"]), money(w["box5"]))))
        over = {who: sum(x for _, x in jobs) for who, jobs in pay.items() if len({e for e, _ in jobs}) > 1}
        over = {who: x for who, x in over.items() if x > rule["wages"]}
        if over:
            held = self.people_in(q, "family_leave_withheld", list(over), "It's the Paid Family and Medical Leave (MA PFML) in box 14 of their W-2s, added up. More than one job may have taken too much.")
            for who, x in held.items():
                out += dollars(max(D(0), money(x, f"{KEY}.family_leave_withheld") - D(rule["wages"]) * D(str(rule["percent"])) / 100))
        return out

    def circuit_breaker(self, ret, fd, q, data, L, B, long_gains, back, untaxed, status, Y, agi):
        """Schedule CB, or {} without a credit. back is what sold investments had cost."""
        rule, people = data["circuit_breaker"], fd["people"]
        if not self.over_65(people, data):
            return {}
        if agi - L["2b"] - L["2c"] - L["2d"] > rule["income"][status]:         # taxed income alone is too much, so there's nothing to ask
            return {}
        x = q.get("circuit_breaker")
        if not isinstance(x, dict):
            raise InputError(f"{KEY}.circuit_breaker is missing. Someone 65 or older may get money back for property tax or rent. Ask about their home, or use {{}} if they don't want the credit.")
        if not x:
            return {}
        if any(p.get("can_be_claimed_as_dependent") for p in people.values()) and flag(x, "claimed_as_dependent", f"{KEY}.circuit_breaker"):
            return {}

        def ask(key, why):
            return self.amount(x, f"circuit_breaker.{key}", why)

        def yes(key):
            return flag(x, key, f"{KEY}.circuit_breaker")
        if x.get("home") not in ("own", "rent"):
            raise InputError(f"{KEY}.circuit_breaker.home must be own or rent.")
        if yes("moved"):
            raise Unsupported("They moved during the year, so Schedule CB needs a separate computation for each home. This skill does one home.")
        if any(c.get("4") for c in fd["sc"]):
            raise Unsupported("The circuit breaker credit counts a business's return of capital as income, and the state doesn't say if that means the cost of goods sold. Ask the Department of Revenue, or use {} for circuit_breaker to go on without the credit.")
        own, C = x["home"] == "own", {}
        if own:
            C["2"] = ask("assessed_value", "It's what the city or town says the home was worth on January 1 of the tax year.")
            if C["2"] > rule["home_value"]:
                return {}
        elif yes("subsidized_or_tax_exempt_landlord"):
            return {}
        W = {"1": max(0, L["10"]), "2": sum(Y.get(k, 0) for k in ("8", "9a", "10"))}
        W["3"] = W["6"] = max(0, W["1"] - W["2"])
        W["7"], W["8"], W["10"] = B.get("9", 0), B.get("6a", 0), B.get("15", 0)
        W["9"] = W["7"] + W["8"]
        W["11"] = W["9"] + W["10"]
        W.update(long_gains)
        W["18"] = sum(long_gains.values())
        C["3"] = W["20"] = W["6"] + W["11"] + W["18"]
        C["4"] = sum(dollars(money(s["box5"])) for s in ret["ssa_1099"])
        C["5"], C["6"] = untaxed, back + ask("other_income", "It's money that isn't on the return: gifts, cash aid, food stamps, workers' compensation, disability or sick pay, and untaxed profit from selling a home. Leave out inheritances and life insurance.")
        C["7"] = C["3"] + C["4"] + C["5"] + C["6"]
        C["8"] = L.get("2b", 0) + L.get("2c", 0) + L.get("2d", 0)
        C["9"] = max(0, C["7"] - C["8"])
        if C["9"] > rule["income"][status]:
            return {}
        floor = percent(C["9"], rule["income_percent"])
        if own:
            C["10"], C["11"] = ask("property_tax", "It's what they paid in the year on this home, for their own part of it and up to one acre."), ask("abatements_interest_betterments", "Add abatements, exemptions, senior work-off credits, interest for paying late, and betterments.")
            C["12"] = max(0, C["10"] - C["11"])
            C["13"] = percent(ask("water_and_sewer", "It's what they paid for water and sewer use. Enter 0 if the town puts it in the property tax."), rule["water_percent"])
            C["14"], C["15"] = C["12"] + C["13"], floor
            C["16"] = C["14"] - floor
            C["17"] = min(C["16"], rule["most"])
            C["multi"], C["acre"], C["t4"] = yes("multi_unit"), yes("over_one_acre"), C["11"]
        else:
            if not x.get("landlord"):
                raise InputError(f"{KEY}.circuit_breaker.landlord is missing. Schedule CB asks for the landlord's name and address.")
            C["18a"] = L.get("14a", 0)
            C["18"], C["19"] = percent(C["18a"], rule["rent_percent"]), floor
            C["20"] = C["18"] - floor
            C["21"], C["landlord"] = min(C["20"], rule["most"]), x["landlord"]
        if C.get("17", C.get("21")) <= 0:
            return {}
        return {**C, "own" if own else "rent": True, "W": W}

    @staticmethod
    def over_65(people, data):
        """65 before January 1, as the booklet says. Someone born on January 1 turns 65 a day too late."""
        return [who for who, p in people.items() if p["_born"] < date(data["year"] + 1 - data["circuit_breaker"]["age"], 1, 1)]

    # ------------------------------------------------ health insurance

    def health(self, fd, q, data, agi):
        """Schedule HC. It stops when there could be a penalty."""
        rule, year, H = data["health"], data["year"], {"size": len(fd["people"]) + len(fd["deps"]), "poor": None, "2": agi}
        x = q.get("health_insurance")
        need = [who for who, p in fd["people"].items() if p["_born"] < date.fromisoformat(rule["exempt_born_from"])]
        why = "Massachusetts wants to know which months each person had health insurance."
        if not isinstance(x, dict) or set(need) - set(x) or set(x) - set(fd["people"]):
            raise InputError(f"{KEY}.health_insurance is missing for {' and '.join(w for w in fd['people'] if w in need and (not isinstance(x, dict) or w not in x)) or 'someone who is on the return'}. {why}")
        uncovered = []
        for who, p in fd["people"].items():
            if who not in need:
                H[who] = {"enrolled": None, "months": [], "plans": [], "names": []}
                continue
            a, at = x[who], f"{KEY}.health_insurance.{who}"
            if not isinstance(a, dict):
                raise InputError(f"{at} needs months, plans and names. {why}")
            months, plans, names = a.get("months"), a.get("plans"), a.get("names") or []
            if months in (0, 12) and not isinstance(months, bool):
                months = list(range(1, months + 1))
            elif isinstance(months, list) and all(m in MONTHS for m in months):
                months = sorted({MONTHS.index(m) + 1 for m in months})
            else:
                raise InputError(f"{at}.months must be 12 for the whole year, 0 for none, or a list like [\"jan\", \"feb\"] of the months with coverage for 15 days or more.")
            if not isinstance(plans, list) or set(plans) - set(PLANS) or bool(plans) != bool(months):
                raise InputError(f"{at}.plans must list the kinds of insurance they had: {', '.join(PLANS)}. Use [] only with 0 months.")
            if {"private", "other_government"} & set(plans) and not names:
                raise InputError(f"{at}.names is missing. List the insurance company, or the government program for other_government.")
            if len(names) > 2:
                raise Unsupported("More than two insurance companies for one person needs Schedule HC-CS, which this skill doesn't fill in.")
            start = first_month(p["_born"], year)
            wanted = set(range(start, 13))
            covered = sorted(wanted & set(months))
            H[who] = {"enrolled": "full" if set(covered) == wanted else "part" if covered else "none", "months": covered, "plans": plans if covered else [], "names": names if covered else [], "start": start}
            if H[who]["enrolled"] != "full" and not set(plans) & set(NO_PENALTY):
                uncovered.append(who)
        if uncovered:
            size, poverty = H["size"], rule["poverty"]
            H["poor"] = agi <= (poverty[size - 1] if size <= len(poverty) else poverty[-1] + (size - len(poverty)) * rule["more"])
            H["asked"] = uncovered
            for who in uncovered:
                gap = most = 0
                for m in range(H[who]["start"], 13):
                    gap = 0 if m in H[who]["months"] else gap + 1
                    most = max(most, gap)
                if not H["poor"] and (H[who]["enrolled"] == "none" or most >= rule["gap"]):
                    raise Unsupported(f"There could be a health care penalty: {'the taxpayer' if who == 'taxpayer' else 'the spouse'} went without health insurance for too long. The penalty depends on what insurance they could have afforded, and Schedule HC "
                                      "lines 8 to 12 work it out. This skill doesn't do that part.")
        return H

    # ------------------------------------------------ the return

    def compute(self, ret, fd, q, data, notes):
        F, s1, people, deps, year = fd["f1040"], fd["s1"] or {}, fd["people"], fd["deps"], ret["tax_year"]
        self.stop_on(q, other_adjustments="They have income or a deduction for Schedule Y, C-2 or E that this skill doesn't handle.", other_credits="They have a credit, or a payback of one, that needs another Massachusetts schedule. This skill doesn't do those.")
        couple = fd["status"] == "mfj"
        status = fd["status"] if fd["status"] in ("mfj", "hoh") else "single"           # no surviving spouse status there
        L, n = {"a": F["9"], "b": F["11a"]}, len(deps)

        # exemptions
        e = data["exemption"]
        old, blind = self.over_65(people, data), [who for who, p in people.items() if p.get("blind")]
        L.update({"2a": e[status], "2b": e["dependent"] * n, "2c": e["age_65"] * len(old), "2d": e["blind"] * len(blind)})
        L["2e"] = fd["sa"].get("4", 0) if fd["itemized"] else 0
        L["2f"] = self.amount(q, "adoption_fees", "It's what they paid a licensed adoption agency.")
        L["2g"] = L["18"] = sum(L[k] for k in ("2a", "2b", "2c", "2d", "2e", "2f"))

        # income
        pensions, pension_off, ira, untaxed = self.retirement(ret, fd, q, year)
        L["3"] = self.wage_line(fd) + F.get("1e", 0)
        L["4"], L["5"] = pensions, dollars(self.bank_interest(fd))
        L["6a"], L["8a"] = sum(c["31"] for c in fd["sc"]), s1.get("7", 0)
        leave = sum((money(x.get("amount")) - money(x.get("repaid")) for i, x in enumerate(ret["unemployment"], 1) if flag(x, "paid_family_leave", f"unemployment #{i}")), D(0))
        X = {"2": ira, "4": s1.get("8v", 0) + s1.get("8f", 0), "5": min(L["8a"], dollars(max(D(0), leave)))}
        L["8a"] -= X["5"]
        X["7"] = L["9"] = X["2"] + X["4"] + X["5"]
        L["10"] = sum(L[k] for k in ("3", "4", "5", "6a", "8a", "9"))

        # interest, dividends and gains
        if ret["tax_exempt_interest"]:
            taxed_bonds = dollars(sum((x for *_, x in self.other_bonds(ret, "Bonds of Massachusetts and its cities, towns and agencies are exempt here, and so are bonds of US territories.")), D(0)))
        else:
            taxed_bonds = 0
        B = {"1": F["2a"] + F["2b"], "2": F["3b"], "5": L["5"]}
        B["4"] = B["1"] + B["2"]
        B["6a"] = self.government_interest(fd, q) + F["2a"] - taxed_bonds
        B["7"] = B["9"] = max(0, B["4"] - B["5"] - B["6a"])
        old_losses = q.get("loss_carryover")
        if not isinstance(old_losses, dict) or not {"short", "long"} <= set(old_losses):
            raise InputError(f"{KEY}.loss_carryover is missing. It's what last year's Massachusetts return left over: short is Schedule B line 40, long is Schedule D line 23. Use {{\"short\": 0, \"long\": 0}} if none. It isn't the same as the federal one.")
        before = {k: abs(dollars(money(old_losses[k], f"{KEY}.loss_carryover.{k}"))) for k in ("short", "long")}
        up = down = back = 0
        S, wins = dict.fromkeys(("1", "2", "3"), 0), {"12": 0, "13": 0, "14": 0}
        for i, x in enumerate(ret["sales"], 1):
            term, row, proceeds, cost = sale_row(x, i, year)
            gain = row["h"] if row else proceeds - cost
            back += proceeds - max(0, gain)
            if term == "short":
                up, down = up + max(0, gain), down + max(0, -gain)
            else:
                at = {"D": "1", "J": "1", "E": "2", "K": "2", "F": "3", "L": "3"}[row["box"]] if row else "1"
                S[at] += gain
                wins[{"1": "12", "2": "13", "3": "14"}[at]] += max(0, gain)
        S["6"] = fd["sd"]["13"] if fd["sd"] else F["7a"]
        S["8"] = -before["long"]
        S["9"] = S["11"] = S["1"] + S["2"] + S["3"] + S["6"] + S["8"]
        B2, S2 = gains(B["9"], up, down, before["short"], S["11"], data)
        B.update(B2)
        S.update(S2)
        short, long = bool(up or down or before["short"]), any(S[k] for k in ("1", "2", "3", "6", "8"))
        wins = {k: x for k, x in {**wins, "17": S["6"]}.items() if x}

        # deductions
        paid = self.by_person(q, "retirement_contributions", people, "It's what came out of their pay for a US or Massachusetts government retirement plan (often in W-2 box 14). Not a 401(k) or an IRA.") if fd["w2s"] else {}
        most = data["social_security_deduction"]
        for who, at in zip(people, ("11a", "11b")):
            own = sum((money(w["box4"]) + money(w["box6"]) for w in fd["w2s"] if w["owner"] == who), D(0)) + (fd["se"].get(who) or {"12": 0})["12"]
            L[at] = min(most, dollars(own + paid.get(who, 0)))
        L["14a"] = self.amount(q, "rent_paid", "It's the rent they paid for their main home in Massachusetts, without utilities or parking.")
        L["14"] = min(data["rent"]["most"], percent(L["14a"], data["rent"]["percent"]))
        Y = self.schedule_y(ret, fd, q, data, couple, pension_off)
        agi = max(0, max(0, L["10"]) - Y["8"] - Y["9a"] - Y["10"]) + B["35"] + S["19"]
        tuition = self.amount(q, "college_tuition", "It's undergraduate tuition and required fees they paid for themselves or a dependent, less scholarships, grants and refunds.")
        Y["11"] = max(0, tuition - percent(agi, data["college_tuition_floor_percent"]))
        L["15"] = Y["19"] = sum(Y.values())
        L["16"] = L["11a"] + L.get("11b", 0) + L["14"] + L["15"]
        L["17"] = max(0, L["10"] - L["16"])
        L["19"] = max(0, L["17"] - L["18"])

        # exemptions that are left over
        extra = max(0, L["18"] - L["17"])
        B["36"] = min(extra, B["35"])
        S["20"] = min(extra - B["36"], S["19"])
        B["37"] = B["35"] - B["36"]
        B["38"] = min(B["37"], B["9"])
        B["39"] = B["37"] - B["38"]
        S["21"] = S["19"] - S["20"]
        S["22"] = percent(S["21"], data["rates"]["long_term_gains"])
        excess = bool(B["36"] or S["20"])

        # tax
        L["20"], L["23a_income"], L["24"] = B["38"], B["39"], S["22"]
        L["21"] = L["19"] + L["20"]
        L["22"] = tax(L["21"], data)
        L["23a"] = L["23"] = percent(L["23a_income"], data["rates"]["short_term_gains"])
        if L["21"] + L["23a_income"] + S["21"] > data["surtax_over"]:
            raise Unsupported("Taxable income is high enough for the 4% surtax, which this skill doesn't do.")
        L["28a"] = L["28"] = L["22"] + L["23"] + L["24"]
        base, each = data["no_tax_status"][status]
        free = base + each * n
        nts = agi <= free
        if nts:
            L["28a"] = L["28"] = L["29"] = 0
        else:
            limit, more = data["limited_income"][status]
            L["29"] = max(0, L["28"] - percent(agi - free, data["limited_income"]["percent"])) if agi <= limit + more * n else 0
        L["32"] = L["28"] - L["29"]
        use = self.use_tax(q, agi, data["use_tax"])
        if q["use_tax"] == "table":
            use += percent(self.amount(q, "big_purchases", "It's the total price of single items of $1,000 or more they bought without sales tax. The table leaves those out."), data["use_tax_percent"])
        L["34"] = use
        L["37"] = L["32"] + L["34"]

        # payments and credits
        held = sum((tax_ for *_, tax_ in self.w2s(fd)), D(0))
        withholders = [(x[2] or "Unemployment benefits", dollars(x[4])) for x in self.payers(ret, people)]
        if len(withholders) > 18:
            raise Unsupported("More than 18 payers withheld Massachusetts tax, which is more than Schedule 62-WH holds.")
        L["38a"], L["38b"] = dollars(held), sum(x for _, x in withholders)
        L["38"] = L["38a"] + L["38b"]
        L["39"], L["40"], L["41"] = self.last_years_credit(q, "It's on line 52 of the 2024 Form 1."), self.estimated(ret), self.extension(q)
        if F["27a"]:
            L["43a"], L["43b"] = len(fd["eic"]["children"]), F["27a"]
            L["43"] = percent(F["27a"], data["eitc_percent"])
        CB = self.circuit_breaker(ret, fd, q, data, L, B, wins, back, untaxed, status, Y, agi)
        L["44"] = CB.get("17", CB.get("21", 0))
        L["46a"] = self.family_credit(fd, q, data)
        L["46"] = L["46a"] * data["family_credit"]["each"]
        L["48"] = L.get("43", 0) + L["44"] + L["46"]
        L["49"] = self.family_leave(fd, q, data)
        L["51"] = L["38"] + L["39"] + L["40"] + L["41"] + L["48"] + L["49"]
        refund, owed = max(0, L["51"] - L["37"]), max(0, L["37"] - L["51"])
        L["52"] = L["54"] = refund
        L["55"] = owed

        H = self.health(fd, q, data, F["11a"])
        businesses, own = [self.business(c) for c in fd["sc"]], {}
        for c in businesses:                            # two businesses can have the same name
            name, n = f"Schedule C, {c['title']}" if len(businesses) > 1 else "Schedule C", 1
            while name in own:
                n += 1
                name = f"Schedule C, {c['title']} ({n})"
            own[name] = c
        B = B if B["2"] or B["1"] > B["5"] or B["6a"] or short or long or excess else {}
        if not short:
            B = {k: x for k, x in B.items() if k not in ("10", "13a", "13c", "15", "16", "18", "19a", "19c", "20", "21", "22", "23", "24", "25", "26", "28", "40")}
        self.advice(ret, fd, q, data, notes, L, B, S if long else {}, people, owed, nts, CB)
        sheets = line_sheets({**LABELS, **dict.fromkeys(own, C_LABELS)},
                             {"Form 1": L, "Schedule HC": H, "Schedule X": X, "Schedule Y": Y, "Schedule B": B, "Schedule D": S if long else {}, "Schedule CB": {k: x for k, x in CB.items() if k in LABELS["Schedule CB"]},
                              **own})
        cover = [("Massachusetts income", L["10"] + (B.get("9", 0) if B else 0)), ("Tax after credits", L["32"]), ("Withheld and paid", L["38"] + L["39"] + L["40"] + L["41"]), ("Refundable credits", L["48"] + L["49"])]
        return {"refund": refund, "owed": owed, "cover": cover, "sheets": sheets, "L": L, "X": X if X["7"] else {}, "Y": Y if Y["19"] else {}, "B": B, "D": S if long else {}, "C": businesses, "CB": CB, "HC": H,
                "agi": agi, "nts": nts, "excess": excess, "status": status, "old": old, "blind": blind, "withholders": withholders}

    @staticmethod
    def business(c):
        """The federal Schedule C, on this state's lines."""
        out = {here: c.get(there, 0) or 0 for here, there in SCHEDULE_C.items() if there}
        out["9"], out["14"], out["18"] = out["9a"] + out["9b"], out["14a"] + out["14b"], out["18a"] + out["18b"]
        net = out["31"]
        out["32"], out["34"], out["35"], out["37"] = min(0, net), max(0, net), net, net
        out["c2a"] = out["c2"]
        return dict(out, title=c["C"] or c["A"])

    def advice(self, ret, fd, q, data, notes, L, B, S, people, owed, nts, CB):
        def say(text):
            notes.append(f"Massachusetts: {text}")
        turns = date(data["year"] + 1 - data["circuit_breaker"]["age"], 1, 1)
        for who, p in people.items():
            if p["_born"] == turns:
                say(f"{given(p)} was born on January 1, {turns.year}. The booklet says 65 before January 1, {data['year'] + 1}, so the age exemption and the circuit breaker credit weren't used. Ask the Department of Revenue if they'd accept them.")
        if fd["sa"].get("4") and not fd["itemized"]:
            say(f"medical costs only count there when they itemize on the federal return. Itemizing could lower Massachusetts tax by up to ${percent(fd['sa']['4'], data['rates']['income']):,}, but the federal tax may go up.")
        left = [f"${-x:,} of {kind}-term losses" for x, kind in ((B.get("40", 0), "short"), (S.get("23", 0), "long")) if x]
        if left:
            say(f"{' and '.join(left)} can be used next year. Keep Schedules B and D, because the federal amount is different.")
        s1_ira = (fd["s1"] or {}).get("20", 0)
        if s1_ira:
            say(f"the ${s1_ira:,} they put in an IRA isn't deductible there. Keep a record, because that much comes back tax-free later.")
        if L["10"] < 0:
            say("the business loss is more than the other income. A loss like that can sometimes be used against other income on Schedule C-2, which this skill doesn't do.")
        if CB.get("6"):
            say("Schedule CB counts what sold investments had cost as income, because the state's page about the credit says so.") if ret["sales"] else None
        due = L["32"] - L["38"] - L["48"] - L["49"]
        if owed and due > data["underpayment_note_over"]:
            say("paying this late in the year can bring a penalty. The state works it out and sends a bill, or they can fill in Form M-2210.")
        if any("masshealth" in x["plans"] for x in (q.get("health_insurance") or {}).values()):
            say("someone who gets MassHealth fills in MassHealth on Schedule HC. The Health Safety Net isn't insurance and doesn't count.")

    # ------------------------------------------------ the forms

    def fill(self, folder, st, form, values):
        """Numbers go to the right end of the digit boxes, a loss puts an X in the box next to it, and ovals are filled in."""
        fields, path = self.MAPS[form], self.blank(folder, st, form)
        size = {name: int(most) for p in PdfReader(str(path)).pages for name, _, _, most, flags in pdfkit.widgets(p, True) if flags & pdfkit.COMB and most}
        text = {}
        for k, x in values.items():
            if isinstance(x, int) and not isinstance(x, bool):
                if x < 0:
                    if f"{k}_loss" not in fields:
                        raise RuntimeError(f"{path.name}: {k} can't be negative")
                    text[f"{k}_loss"] = True
                x = str(abs(x))
                if fields[k] in size:
                    if len(x) > size[fields[k]]:
                        raise RuntimeError(f"{path.name}: {x} doesn't fit in {k}")
                    x = x.rjust(size[fields[k]])
                elif len(x) > 3:
                    x = f"{int(x):,}"
            text[k] = x
        return pdfkit.fill(path, fields, text, True, ovals=[k for k in fields if not k.endswith("_loss")])

    def forms(self, ret, fd, st, private, folder):
        people, deps, L, H = fd["people"], fd["deps"], st["L"], st["HC"]
        you, sp, a = people["taxpayer"], people.get("spouse"), ret["address"]

        def digits(x):
            return "".join(c for c in str(x or "") if c.isdigit())

        def head(p, ssn):
            return {"first": p["first"], "mi": (p.get("middle_initial") or "")[:1], "last": surname(p), "ssn": digits(ssn)}

        def shown(values, form, keep=()):
            """What has a box. Zeros stay blank, apart from the lines in keep."""
            return {k: x for k, x in values.items() if k in self.MAPS[form] and (x or k in keep)}
        me = head(you, private.get("taxpayer_ssn"))
        street = " ".join(str(x) for x in (a["street"], a.get("apt")) if x)
        phone = digits(you.get("phone"))
        v = {**me, "street": street, "city": a["city"], "state": a["state"], "zip": digits(a["zip"]), st["status"]: True, "email": you.get("email"), "phone": phone if len(phone) == 10 else "", "digital": ret["digital_assets"],
             "minor": is_minor(you, ret["tax_year"]), "2b_count": len(deps), "2c_count": len(st["old"]), "2d_count": len(st["blind"]), "nts": st["nts"], "excess": st["excess"], **shown(L, "form-1", ("28", "32") if st["nts"] else ())}
        v.update({f"{k}_{'you' if who == 'taxpayer' else 'spouse'}": True for k, whos in (("2c", st["old"]), ("2d", st["blind"])) for who in whos})
        if sp:
            x = head(sp, private.get("spouse_ssn"))
            v.update({f"sp_{k}": t for k, t in x.items()}, sp_minor=is_minor(sp, ret["tax_year"]))
        if L.get("43"):
            v.update({"43a": L["43a"] or "0", "43c": f".{st['data']['eitc_percent']}"})
        v.update({"46b": st["data"]["family_credit"]["each"]} if L["46"] else {"46a": None})
        if st["refund"]:
            v.update({k: x for k, x in self.bank_values(private).items() if k in self.MAPS["form-1"]})
        out = [("Form 1", self.fill(folder, st, "form-1", {k: x for k, x in v.items() if x is not None and x is not False and not (k.endswith("_count") and not x)}))]

        v = {**me, "1a": you["_born"].strftime("%m%d%Y"), "1c": H["size"], "2": H["2"] or "0".rjust(8)}
        if sp:
            v["1b"] = sp["_born"].strftime("%m%d%Y")
        if not any(H[who]["enrolled"] for who in people):
            v.pop("2")
        for who in people:
            w, x = WHO[who], H[who]
            if x["enrolled"]:
                v[f"{w}_{x['enrolled']}"] = True
                v.update({f"{w}_{k}": True for k in x["plans"]})
                v.update({f"{w}_name{i}": t[:36 if w == "you" or i == 1 else 17] for i, t in enumerate(x["names"], 1)})
                if H["poor"] is False and who in H["asked"]:
                    v.update({f"{w}_{m}": True for m in x["months"]})
        if H["poor"] is not None:
            v["poor_yes" if H["poor"] else "poor_no"] = True
        pages = self.fill(folder, st, "schedule-hc", v)
        out.append(("Schedule HC", [pages[0], *pages[2:]]))         # the second one only says to skip the rest, and has no page number

        rows, eitc = self.dependents(ret, fd, st, private), [id(c) for c in fd["eic"]["children"]] if L.get("43") else []
        if rows:
            v = {"ssn": me["ssn"]}
            for i, (d, ssn) in enumerate(rows, 1):
                v.update({f"{i}_{k}": x for k, x in {**head(d, ssn), "relationship": d.get("relationship"), "dob": d["_born"].strftime("%m%d%Y") if d.get("_born") else "", "eitc": id(d) in eitc,
                                                     "disabled": bool(d.get("disabled")) or d["first"] in ret[KEY]["cannot_care_for_self"]}.items()})
            out.append(("Schedule DI", self.fill(folder, st, "schedule-di", v)))
        for name, form, values in (("Schedule X", "schedule-x", st["X"]), ("Schedule Y", "schedule-y", st["Y"]), ("Schedule B", "schedule-b", st["B"])):
            if values:
                out.append((name, self.fill(folder, st, form, {**me, **shown(values, form)})))
        for c, own in zip(st["C"], fd["sc"]):
            p = people[own["owner"]]
            x = head(p, private.get("spouse_ssn" if own["owner"] == "spouse" else "taxpayer_ssn"))
            name = f"Schedule C for {c['title']}" if len(st["C"]) > 1 else "Schedule C"
            pages = self.fill(folder, st, "schedule-c", {**x, "ssn2": x["ssn"], "name": own.get("C"), "ein": digits(own.get("D")), "what": own["A"], "code": digits(own["B"]), "street": street, "city": a["city"], "state": a["state"], "zip": digits(a["zip"])[:5],
                                                        "employees": "0".rjust(5), "cash": True, "active": True, "new": bool(own.get("H")), "pays": bool(own.get("I_yes")), "33a": c["31"] < 0, "cost_method": any(c[k] for k in ("c1", "c7")),
                                                        **shown(c, "schedule-c", ("37",))})
            out.append((name, pages if any(c[k] for k in ("c1", "c2", "c6", "c8")) else pages[:2]))
        if st["D"]:
            out.append(("Schedule D", self.fill(folder, st, "schedule-d", {**me, **shown(st["D"], "schedule-d")})))
        if st["CB"]:
            C = st["CB"]
            po_box = "box" in a["street"].lower()
            out.append(("Schedule CB", self.fill(folder, st, "schedule-cb", {**me, "street": "" if po_box else street, "city": "" if po_box else a["city"], "state": "" if po_box else a["state"], "zip": "" if po_box else digits(a["zip"])[:5],
                                                                             **shown({k: x for k, x in C.items() if k != "W"}, "schedule-cb"), **shown({f"w{k}": x for k, x in C["W"].items()}, "schedule-cb")})))
        if st["withholders"]:
            v = {"name": " & ".join(f"{given(p)} {surname(p)}" for p in people.values()), "ssn": me["ssn"], "5": L["38b"], "15a": sum(x for _, x in st["withholders"][4:])}
            for i, (payer, x) in enumerate(st["withholders"], 1):
                v.update({f"p{i}": payer, f"h{i}": x})
            pages = self.fill(folder, st, "schedule-62-wh", {k: x for k, x in v.items() if x})
            out.append(("Schedule 62-WH", pages if len(st["withholders"]) > 4 else pages[:1]))
        return out

    @staticmethod
    def dependents(ret, fd, st, private):
        """[(person, Social Security number)] for Schedule DI: every dependent, and other children who count for the earned income credit."""
        numbers = private.get("dependent_ssns") or []
        rows = [(d, numbers[i] if i < len(numbers) else "") for i, d in enumerate(fd["deps"])]
        if st["L"].get("43"):
            others, numbers = (ret.get("eitc") or {}).get("other_children") or [], private.get("other_children_ssns") or []
            rows += [(c, numbers[i] if i < len(numbers) else "") for i, c in enumerate(others) if any(c is k for k in fd["eic"]["children"])]
        return rows

    def filing(self, ret, fd, st, private):
        data, L, C = st["data"], st["L"], st["CB"]
        listed = [d["first"] for d, _ in self.dependents(ret, fd, st, private)]
        attach = []
        if L["38a"]:
            attach.append("Add the state copy of every W-2 that shows Massachusetts tax withheld.")
        if st["withholders"]:
            attach.append("Add a copy of every 1099 that shows Massachusetts tax withheld, behind Schedule 62-WH.")
        if st["B"].get("6a"):
            attach.append(f"Behind Schedule B, add a page that lists the payers and amounts in line 6a: the ${st['B']['6a']:,} of interest and dividends from US or Massachusetts bonds.")
        plans = [x for who in fd["people"] for x in st["HC"][who]["plans"]]
        write = []
        if {"private"} & set(plans):
            attach.append("Add each Form MA 1099-HC, behind Schedule HC. The insurance company sends it in January.")
            write.append("On Schedule HC, page 1, write the subscriber number under each insurance company. It's on Form MA 1099-HC, or on the insurance card.")
        if st["withholders"]:
            write.append("On Schedule 62-WH, write each payer's tax number. It's on the 1099.")
        if any(c["c5"] for c in st["C"]):
            attach.append("Add a page that lists what's in line 5 of Schedule C-1, the third page of Schedule C.")
        name = ret.get("qualifying_person_name")
        if name and not any(given(d) in name or d["first"] in name for d in (*fd["deps"], *(x for x, _ in self.dependents(ret, fd, st, private)))):
            write.append(f"Massachusetts wants the person who makes them head of household on Schedule DI. Print a blank Schedule DI, or use the next empty row, and write in {name}: name, Social Security number, birth date and relationship.")
        if C and "box" in ret["address"]["street"].lower():
            write.append("On Schedule CB, write the street address of their home. A PO box isn't accepted there.")
        write.append("On Form 1, page 1, fill in an oval if it applies: a name change, a custodial parent who released a child's exemption, or $1 for the election fund, which doesn't change the tax.")
        numbers = "They go at the top of all four pages of Form 1, and at the top of each schedule." + (f" On Schedule DI, write the numbers for {', '.join(listed)} too." if listed else "")
        return {"sign": "Form 1, page 1", "ssn_where": numbers, "bank_where": "on Form 1 page 4, under line 54" if st["refund"] else "", "print": "Use plain white letter paper, one side only. Write in black ink, and fill in ovals all the way.",
                "write": write, "attach": attach, "stack": "Don't cut the schedules apart.", "address": data["mail"]["payment" if st["owed"] else "refund"],
                "pay": "Pay from a bank account at mass.gov/masstaxconnect. Or make a check out to \"Commonwealth of Massachusetts\", write your Social Security number on the front, at the lower left, and put it in the envelope."}
