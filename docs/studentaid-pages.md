# Fallback pages from studentaid.gov

Use these only if Emory does not give permission. The reasons and conditions are
in DECISIONS.md, C5. The addresses came from search results on 2026-12-11. The
pages themselves have not been opened by the AI, so skip any that has moved.

| File name | Page |
|---|---|
| `01-types-of-aid` | https://studentaid.gov/understand-aid/types |
| `02-how-aid-works` | https://studentaid.gov/h/understand-aid/how-aid-works |
| `03-eligibility` | https://studentaid.gov/understand-aid/eligibility/requirements |
| `04-regain-eligibility` | https://studentaid.gov/understand-aid/eligibility/regain |
| `05-grants` | https://studentaid.gov/understand-aid/types/grants |
| `06-pell` | https://studentaid.gov/understand-aid/types/grants/pell |
| `07-work-study` | https://studentaid.gov/understand-aid/types/work-study |
| `08-loans` | https://studentaid.gov/understand-aid/types/loans |
| `09-sub-unsub-loans` | https://studentaid.gov/understand-aid/types/loans/subsidized-unsubsidized |
| `10-interest-rates` | https://studentaid.gov/understand-aid/types/loans/interest-rates |
| `11-fafsa-deadlines` | https://studentaid.gov/apply-for-aid/fafsa/fafsa-deadlines |
| `12-dependency` | https://studentaid.gov/apply-for-aid/fafsa/filling-out/dependency |
| `13-parent-info` | https://studentaid.gov/apply-for-aid/fafsa/filling-out/parent-info |
| `14-update-fafsa` | https://studentaid.gov/help/update-fafsa-info |
| `15-how-calculated` | https://studentaid.gov/complete-aid-process/how-calculated |
| `16-when-paid` | https://studentaid.gov/help-center/answers/article/when-will-i-receive-my-financial-aid |
| `17-repayment` | https://studentaid.gov/manage-loans/repayment |
| `18-in-school-deferment` | https://studentaid.gov/manage-loans/lower-payments/get-temporary-relief/deferment/in-school |
| `19-forbearance` | https://studentaid.gov/manage-loans/lower-payments/get-temporary-relief/forbearance |
| `20-2026-law-changes` | https://studentaid.gov/announcements-events/big-updates |

## How to save them

1. Use Chrome or Edge, **signed out** of studentaid.gov, so no personal details
   are saved.
2. Open the page and wait for it to finish loading. Open every collapsed
   section ("Show more", plus signs, arrows).
3. Press Ctrl+S. Set "Save as type" to **Webpage, Complete**.
4. Save to `corpus/real/studentaid-html/` with the file name from the table, for
   example `01-types-of-aid.html`. Leave the `_files` folder the browser makes.
5. Save only the first page, then stop and check that its text and headings
   convert properly. Save the rest after that.

Save all pages on the same day if possible. Git ignores everything in
`corpus/real/`. The browser normally records the page address inside the file.
The saved pages are later turned into the Markdown format the app loads.
