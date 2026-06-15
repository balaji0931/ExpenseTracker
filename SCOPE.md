# SCOPE.md — Anomaly Log & Database Schema

## Anomalies Found in expenses_export.csv

Through manual review of the CSV data and rule-based detection logic, I identified **22+ data problems**. Each one is detected by the importer's rule-based anomaly detector, surfaced to the user in the import report, and handled according to the documented policy below.

### 1. Duplicate Expense (Rows 5-6)
- **Problem**: "Dinner at Marina Bites" (row 5) and "dinner - marina bites" (row 6) — same date, payer (Dev), amount (₹3200)
- **Detection**: String similarity > 0.6 + same date + same payer + same amount
- **Policy**: Flag row 6 as `duplicate`. Keep row 5. Require user approval before deletion.
- **Why**: Meera explicitly requested approval before any deletions.

### 2. Comma in Amount (Row 7)
- **Problem**: Electricity Feb amount is `"1,200"` instead of `1200`
- **Detection**: Check for comma character in amount field
- **Policy**: Strip commas, parse as 1200. Log transformation as info-level anomaly.

### 3. Inconsistent Name Casing (Row 9)
- **Problem**: `priya` (lowercase) instead of `Priya`
- **Detection**: Compare normalized (title-case) name to raw name
- **Policy**: Auto-normalize to title case. Log transformation.

### 4. Fractional Paisa (Row 10)
- **Problem**: Cylinder refill amount is `899.995` — has 3 decimal places
- **Detection**: Check if amount has more than 2 decimal places
- **Policy**: Round to 2 decimal places (900.00). Log transformation.

### 5. Unknown Payer / Fuzzy Name Match (Row 11)
- **Problem**: `Priya S` as payer — likely means `Priya`
- **Detection**: Fuzzy string matching (SequenceMatcher similarity > 0.5) against known names
- **Policy**: Map to `Priya`. Require user approval.

### 6. Missing Payer (Row 13)
- **Problem**: "House cleaning supplies" has empty `paid_by` field
- **Detection**: Check for empty/null paid_by
- **Policy**: Import expense with status `pending`. Require manual resolution. Never guess.

### 7. Settlement Logged as Expense (Row 14)
- **Problem**: "Rohan paid Aisha back" — notes say "this is a settlement not an expense??"
- **Detection**: Keywords "paid" + "back" in description, "settlement" in notes, empty split_type with single recipient
- **Policy**: Convert to Settlement record (Rohan → Aisha ₹5000). Not an expense.

### 8. Percentages Don't Sum to 100% (Row 15)
- **Problem**: Pizza Friday percentages: 30+30+30+20 = 110%
- **Detection**: Sum all percentage values from split_details
- **Policy**: Flag as error. Import with status `pending`. Require user correction.

### 9. Mixed Date Formats (Rows 16-18, 27)
- **Problem**: Dates use DD/MM/YYYY format instead of YYYY-MM-DD: `01/03/2026`, `03/03/2026`, `05/03/2026`
- **Detection**: Try YYYY-MM-DD first, then DD/MM/YYYY, then Mon DD
- **Policy**: Parse as DD/MM/YYYY. Log format conversion as info.

### 10. Ambiguous Date (Row 34)
- **Problem**: `04/05/2026` — could be April 5 or May 4. Note says "is this April 5 or May 4?"
- **Detection**: Both DD and MM values are ≤ 12 and different
- **Policy**: Default to DD/MM/YYYY (May 4, 2026). Flag as ambiguous. Require approval.

### 11. USD Expenses (Rows 20-21, 23, 26)
- **Problem**: Goa trip expenses in USD — CSV treats them as if a dollar equals a rupee
- **Detection**: Check currency field for 'USD'
- **Policy**: Store original currency + fixed exchange rate (85.0 INR/USD). Calculate `amount_inr = amount × 85`. Store both original and converted amounts.
- **Why 85.0**: Documented fixed rate rather than API call, so balances are reproducible and explainable.

### 12. Negative Amount (Row 26)
- **Problem**: "Parasailing refund" has amount `-30 USD`
- **Detection**: Check if parsed amount < 0
- **Policy**: Treat as refund/credit. Import as active expense with negative amount reversed (stored as positive, but payer gets credit back).

### 13. Temporary Non-Member Participant (Row 23)
- **Problem**: "Dev's friend Kabir" in split_with — not a regular flatmate
- **Detection**: Name contains possessive ("'s") or is not in core member set + notes mention "friend"
- **Policy**: Create as guest user (is_guest=True). No login account needed.

### 14. Missing Currency (Row 28)
- **Problem**: "Groceries DMart" has empty currency field
- **Detection**: Check for empty/null currency
- **Policy**: Default to INR (all surrounding domestic expenses are INR). Log as warning. Require approval.

### 15. Whitespace in Amount (Row 29)
- **Problem**: Electricity Mar amount has leading/trailing spaces: `" 1450 "`
- **Detection**: Compare stripped amount to raw amount
- **Policy**: Strip whitespace, parse as 1450. Log transformation.

### 16. Zero Amount (Row 31)
- **Problem**: "Dinner order Swiggy" has amount `0`. Notes: "counted twice earlier - fixing later"
- **Detection**: Check if parsed amount == 0
- **Policy**: Import with status `cancelled`. Not included in balance calculations.

### 17. Inactive Member in Split (Row 36)
- **Problem**: "Groceries BigBasket" dated 2026-04-02 includes Meera, but she moved out end of March
- **Detection**: Check if any split participant has left_at before the expense date
- **Policy**: Flag as warning. Require approval to remove Meera from the split.

### 18. Conflicting Duplicate - Different Amounts (Rows 24-25)
- **Problem**: "Dinner at Thalassa" ₹2400 (row 24, paid by Aisha) vs "Thalassa dinner" ₹2450 (row 25, paid by Rohan). Note on row 25: "Aisha also logged this I think hers is wrong"
- **Detection**: Same date + similar description + different amounts or different payers
- **Policy**: Keep row 25 (₹2450, since note says row 24 is wrong). Mark row 24 as `duplicate`. Require approval.

### 19. Deposit Recorded as Expense (Row 38)
- **Problem**: "Sam deposit share" — Sam paying Aisha ₹15000 for his deposit, not a shared expense
- **Detection**: "deposit" in description + single recipient in split_with
- **Policy**: Convert to Settlement (Sam → Aisha ₹15000). Not a shared expense.

### 20. Split Type / Split Details Mismatch (Row 42)
- **Problem**: split_type is "equal" but split_details contains share values: "Aisha 1; Rohan 1; Priya 1; Sam 1"
- **Detection**: split_type == 'equal' AND split_details is non-empty
- **Policy**: Use split_type as source of truth (equal split). Ignore extra details. Log mismatch.

### 21. Trailing Space in Name (Row 27)
- **Problem**: `"rohan "` has a trailing space (plus lowercase)
- **Detection**: Name != name.strip() or name != name.title()
- **Policy**: Trim whitespace + title case → "Rohan". Log transformation.

### 22. Empty Trailing Row (Row 44)
- **Problem**: Last row in CSV is completely empty
- **Detection**: All fields are empty/whitespace
- **Policy**: Skip silently. Log as info.

### 23. Incomplete Date Format (Row 27)
- **Problem**: `Mar 14` — no year specified
- **Detection**: Parse fails for YYYY-MM-DD and DD/MM/YYYY, succeeds for Mon DD format
- **Policy**: Assume year 2026 (matches surrounding expenses). Log as info.

---

## Database Schema

### User
| Column | Type | Notes |
|--------|------|-------|
| id | BigInt PK | Auto |
| username | VARCHAR(150) | Unique, used for login |
| email | VARCHAR(254) | |
| password | VARCHAR(128) | Hashed by Django |
| is_guest | BOOLEAN | True for temporary participants (e.g., Kabir) |

### Group
| Column | Type | Notes |
|--------|------|-------|
| id | BigInt PK | Auto |
| name | VARCHAR(200) | Group display name |
| created_by | FK → User | Who created this group |
| created_at | DateTime | Auto |

### GroupMembership
| Column | Type | Notes |
|--------|------|-------|
| id | BigInt PK | Auto |
| group | FK → Group | |
| user | FK → User | |
| joined_at | DATE | When the member joined |
| left_at | DATE NULL | NULL = still active. Set when member leaves |

**Why this table matters**: Meera leaves end of March, Sam joins mid-April, Dev is only in the Goa trip group. Without temporal membership tracking, we can't correctly answer "should Meera be charged for April expenses?" (No) or "should Sam be charged for March electricity?" (No).

### Expense
| Column | Type | Notes |
|--------|------|-------|
| id | BigInt PK | Auto |
| group | FK → Group | |
| description | VARCHAR(500) | |
| amount | DECIMAL(12,2) | Original amount in original currency |
| currency | VARCHAR(3) | INR or USD |
| exchange_rate | DECIMAL(10,4) | 1.0 for INR, 85.0 for USD |
| amount_inr | DECIMAL(12,2) | amount × exchange_rate — used for all balance calculations |
| paid_by | FK → User NULL | NULL when payer is unknown |
| date | DATE | |
| split_type | VARCHAR(20) | equal / unequal / percentage / share |
| status | VARCHAR(20) | active / pending / cancelled / duplicate |
| notes | TEXT | |
| csv_row | INT NULL | Which CSV row this came from (NULL for manually created) |

### ExpenseShare
| Column | Type | Notes |
|--------|------|-------|
| id | BigInt PK | Auto |
| expense | FK → Expense | |
| user | FK → User | |
| share_value | DECIMAL(10,4) NULL | Raw value (percentage, share count, or fixed amount) |
| amount_owed | DECIMAL(12,2) | Calculated INR amount this user owes |

### Settlement
| Column | Type | Notes |
|--------|------|-------|
| id | BigInt PK | Auto |
| group | FK → Group | |
| paid_by | FK → User | Person paying |
| paid_to | FK → User | Person receiving |
| amount | DECIMAL(12,2) | |
| currency | VARCHAR(3) | |
| date | DATE | |
| notes | TEXT | |
| csv_row | INT NULL | |

### ImportReport
| Column | Type | Notes |
|--------|------|-------|
| id | BigInt PK | Auto |
| group | FK → Group | |
| imported_by | FK → User | |
| imported_at | DateTime | |
| total_rows | INT | |
| successful | INT | |
| anomalies_count | INT | |
| file_name | VARCHAR(255) | |

### ImportAnomaly
| Column | Type | Notes |
|--------|------|-------|
| id | BigInt PK | Auto |
| report | FK → ImportReport | |
| row_number | INT | CSV row number |
| anomaly_type | VARCHAR(50) | e.g., duplicate_exact, missing_payer, etc. |
| severity | VARCHAR(20) | info / warning / error |
| description | TEXT | Human-readable explanation |
| original_value | TEXT | What the CSV had |
| corrected_value | TEXT | What we changed it to |
| action_taken | VARCHAR(50) | auto_corrected / pending_approval / skipped / converted |
| requires_approval | BOOLEAN | Does user need to approve this? |
| approved | BOOLEAN NULL | NULL=pending, True=approved, False=rejected |
| related_expense | FK → Expense NULL | Links anomaly to the created expense |
