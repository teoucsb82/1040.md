# company.json

Two complete examples are in `examples/corporate/` in the repository. No EIN, Social Security or bank number ever goes in this file.

Amounts are dollars, with or without cents. Leave out an income or expense that's zero. Every yes/no question needs `true` or `false`, and every one has to be asked.

## Screening

These go under `screening`. Ask each one. `true` stops the return.

| Key | Ask |
|---|---|
| `s_corporation_or_llc` | Is it an S corporation or an LLC? |
| `fiscal_year` | Does its tax year end on a date other than December 31? |
| `subsidiary_or_controlled_group` | Does another company own it, or do the same few people own another corporation? |
| `owns_other_businesses` | Does it own part of another company, partnership or trust? |
| `foreign_activity` | Any income, employees, developers, accounts or lenders outside the US? |
| `sold_property_or_investments` | Did it sell stock, crypto, equipment or other property, or get paid in crypto? |
| `bought_equipment` | Did it buy computers, vehicles or equipment this year or before that it isn't deducting as small supplies? |
| `rental_or_royalty_income` | Any rent or royalties coming in? |
| `tax_credits` | Is it claiming a credit, such as the research credit? |
| `old_research_costs` | Is it still writing off software or research costs from 2022 to 2024? |
| `ownership_change` | Did holders of 80% or more of the stock change this year? Or did a lot of stock change hands, or go to new investors, while it has old losses to use? |
| `sold_or_received_assets` | Did it sell most of its assets, or trade stock for property worth over $1 million? |
| `special_corporation` | Is it a bank, insurer, co-op, nonprofit, fund, farm or cannabis business? |
| `disaster_or_law_enforcement_items` | Any disaster losses, government fines or settlements, lobbying costs or tax shelters? |
| `public_or_bond_issuer` | Is its stock on an exchange, or has it sold bonds? |
| `federal_tax_audit` | Has the IRS ever audited it? |
| `dividends_over_profits` | Did it pay owners anything other than salary or repaying a loan? |
| `amended_return` | Has this year's return already been filed? |

## Company

- `tax_year`: 2025
- `states`: such as `["DE", "CA"]`, or `[]`
- `company`: `name`, `address` (`street`, `room`, `city`, `state`, `zip`), `date_incorporated` (YYYY-MM-DD), `state_of_incorporation`, `business_code` (six digits, listed at the end of the Form 1120 instructions), `business_activity`, `product_or_service`, `accounting` (`cash` or `accrual`), and yes/no: `name_changed`, `address_changed`, `final_return`, `personal_service` (owners mainly sell their own work in health, law, engineering, accounting, consulting or the arts). The address is where the business is run, never the registered agent's.
- `officer`: `name`, `title`, `phone`, `email`. The person who signs.
- `answers`: `number_of_shareholders`, and yes/no: `made_payments_that_need_1099s`, `sent_required_1099s`, `files_10_or_more_returns` (every type counts: W-2s, 1099s, payroll returns)
- `owners`: everyone who holds stock at year end. Each has `name`, `kind` (`individual` or `entity`), `percent`, `us_person` (citizen or resident). Anyone with 20% or more also needs `citizenship` and `address`. Count stock held by close family together. If small holders are left out, set `other_owners_under_20_percent` to `true`.
- `total_assets_at_year_end`: cash, money owed to it, inventory and everything else it owns, from the books

## Money

- `business_opened`: the date it opened to customers, or `null` if it hasn't
- `income`: `receipts`, `refunds_to_customers`, `interest`, `tax_exempt_interest`, `money_market_dividends` (only from money market funds; other dividends aren't covered), `other` (list of `what`, `amount`)
- `cost_of_goods`, only if it sells goods: `beginning_inventory`, `purchases`, `labor`, `other` (list), `ending_inventory` at cost, `same_counting_as_last_year`
- `expenses`:
  - `officer_pay`, `wages`, `repairs`, `rent`, `interest`, `advertising`, `retirement_plans`, `employee_benefits`
  - `taxes`: list of `what`, `paid_to`, `amount`, `kind`. The kind is `california_corporation` for California franchise or income tax, `other_income_tax` for other states' income taxes, or `not_on_income` for payroll, property and Delaware franchise tax. Leave out federal income tax and penalties.
  - `charity`: money given to qualified charities, with receipts
  - `meals`: the full cost of business meals. The script takes half. Entertainment isn't deductible.
  - `research_us`: software development and research done in the US, paid in 2025. Work done abroad is `foreign_activity`.
  - `startup_costs`: ordinary business costs from before it opened
  - `organization_costs`: legal and state fees to create the corporation. Costs of selling stock don't count.
  - `other`: list of `what`, `amount`, such as hosting, insurance, software and accounting
- `earlier_startup_costs`: if it opened in an earlier year and is still writing off those costs, a list of `kind`, `total_cost` (the original total). Keep start-up and organizational costs separate.
- `payments`: `last_year_overpayment`, `estimated`, `with_extension`, `keep_overpayment_for_next_year`
- `loss_carryovers`: unused losses from earlier returns.
  - `federal`: list of `year`, `amount`
  - `california`: list of `year`, `type`, `sic_code`, `original`, `left`, copied from last year's form FTB 3805Q
- `charity_carryovers`: `federal` and `california`, each a list of `year`, `amount`

## california

Yes/no:

| Key | Ask |
|---|---|
| `registered_with_secretary_of_state` | Was it formed in California, or registered there as an out-of-state company? |
| `first_california_year` | Is this its first tax year in California? |
| `all_income_from_california` | Is all of its business run from and taxed by California? Sales to customers elsewhere can count as income from other states, so ask |
| `inactive_everywhere` | Did it do nothing at all this year? |
| `bought_control_of_a_company` | Did it take over a company that owns California real estate, or leases it for 35 years or more or from the government? |
| `control_of_company_changed` | Did someone take over this company while it owned or leased California real estate that way? |
| `property_moved_in_without_reassessment` | Was California real estate moved into it without a new property tax assessment, and then more than half the stock changed hands? |
| `same_people_control_other_companies` | Do the same owners control other companies? |
| `filed_unclaimed_property_report` | Has it ever filed an unclaimed property report with the State Controller? If so, add `last_unclaimed_property_report` (date) and `last_unclaimed_property_amount` |
| `needed_to_efile_for_another_reason` | Has the state told it to e-file or pay electronically? |

Also: `started_in_california` (date), `information_returns_filed` (`"yes"`, `"no"` or `"not needed"`), `use_tax` (tax owed on untaxed purchases, 0 if none), `sic_code` (four digits, only for a loss), `corporation_number` and `secretary_of_state_number` (public numbers, fine to include), `payments` (`last_year_overpayment`, `estimated`, `withheld`, `with_extension`, `keep_overpayment_for_next_year`).

## delaware

- `stock`: every class in the certificate of incorporation, as `name`, `authorized`, `par_value` (`null` if it has none)
- `issued_shares`: all shares actually issued, every class together
- `gross_assets`: total assets from the federal return for the same year
- `authorized_shares_changed`: did the authorized number change during the year?
- `did_any_business`: false only if it did none of the business it was formed for, all year
- `directors`: list of `name`, `address`
- `does_business_there`: true if it has an office, workers or property in Delaware
