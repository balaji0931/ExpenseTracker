# DECISIONS.md — Decision Log

Every significant decision, the options considered, and why I chose what I did.

---

## 1. Tech Stack: Django + React

**Options considered**:
- Node.js + Express + React
- Django + React
- Flask + React

**Decision**: Django + Django REST Framework + React

**Why**: The Spreetail JD explicitly mentions Django REST APIs and React. Using the exact stack they work with shows I can hit the ground running. Django's ORM also makes relational DB work straightforward.

---

## 2. Database: PostgreSQL (Neon)

**Options considered**:
- SQLite (simplest)
- PostgreSQL local
- PostgreSQL on Neon (managed)

**Decision**: Neon PostgreSQL

**Why**: Assignment requires relational DB. SQLite works locally but doesn't deploy well. Neon gives free managed PostgreSQL with zero setup — same engine as production.

---

## 3. Auth: DRF Token Authentication

**Options considered**:
- JWT (djangorestframework-simplejwt)
- Session auth
- DRF Token auth

**Decision**: DRF Token auth

**Why**: Simplest option that works for a SPA. One token per user, stored in localStorage. No refresh token complexity. JWT is overkill for this scope — we don't need stateless verification or token expiry for a demo app.

---

## 4. Temporal Membership (GroupMembership with joined_at / left_at)

**Options considered**:
- Simple many-to-many (Group ↔ User)
- Membership table with dates

**Decision**: Separate GroupMembership table with joined_at and left_at fields

**Why**: The assignment explicitly requires membership changes over time. Meera leaves in March, Sam joins in April, Dev only participates during the Goa trip. Without temporal tracking, we can't answer "should Sam pay for March electricity?" (No) or "should Meera be in April expenses?" (No). A simple M2M would lose this history.

---

## 5. Anomaly Detection: Rule-based Python, not LLM

**Options considered**:
- OpenAI API for anomaly detection
- Rule-based Python functions

**Decision**: Pure Python rule-based detection

**Why**: Every rule is a simple if-statement I can trace in the live interview. "How does your app detect duplicates?" → I point to the similarity() function and the threshold. LLM-based detection would be a black box — I couldn't explain why it flagged something or modify the logic on the spot. The assignment says "submitting code you have not read will fail."

---

## 6. USD Exchange Rate: Fixed 85.0 INR/USD

**Options considered**:
- Fetch live rate from API (e.g., exchangerate-api.com)
- Use historical rate for the expense date
- Fixed documented rate

**Decision**: Fixed rate of 85.0 INR/USD, documented in code

**Why**: A live API adds an external dependency that can fail during import. Historical rates require another API. A fixed, documented rate is reproducible — everyone gets the same balance calculation. If the rate needs to change, it's one constant in `importer/views.py` line 24. The rate is stored per-expense, so we could change it per-row later without schema changes.

---

## 7. Duplicate Detection: Similarity Threshold > 0.6

**Options considered**:
- Exact string match on description
- Fuzzy match with threshold
- Manual flagging only

**Decision**: SequenceMatcher with 0.6 threshold + same date + same payer + same amount

**Why**: "Dinner at Marina Bites" vs "dinner - marina bites" wouldn't match on exact string. The 0.6 threshold catches obvious duplicates without being too aggressive. Combined with same-date and same-payer checks, it's precise enough. I chose SequenceMatcher over Levenshtein because it's in Python's standard library — no extra dependency.

---

## 8. Conflicting Duplicates: Trust the Note

**Options considered**:
- Keep the first entry
- Keep the higher amount
- Keep whichever has a note explaining the conflict

**Decision**: Keep the row with explanatory notes, mark the other as duplicate

**Why**: Row 25 (Thalassa dinner, ₹2450) has a note: "Aisha also logged this I think hers is wrong." This is explicit human context. Automatically keeping the first entry would be a "silent guess." The note-based approach respects the data the users actually wrote.

---

## 9. Settlement Detection: Keyword + Structure Analysis

**Options considered**:
- Only detect if split_type is empty
- Keyword matching on description/notes
- Manual tagging

**Decision**: Combine keyword matching ("paid back", "settlement", "deposit") with structural checks (empty split_type, single recipient)

**Why**: Row 14 has both keyword signals ("paid...back" in description, "settlement" in notes) AND structural signals (no split_type, single person in split_with). Using multiple signals reduces false positives. Row 38 ("Sam deposit share") is caught by "deposit" + single recipient.

---

## 10. Percentage Errors: Block, Don't Guess

**Options considered**:
- Normalize percentages to sum to 100%
- Reject and require manual fix
- Use percentages as-is (even if wrong)

**Decision**: Flag as error, import with status `pending`, require user correction

**Why**: If percentages sum to 110%, normalizing them would silently change everyone's share. That's exactly the "silent guess" the assignment warns against. Better to surface the error and let the user fix it.

---

## 11. Missing Payer: Pending Status, Never Guess

**Options considered**:
- Skip the expense entirely
- Assign to a default user
- Import as pending

**Decision**: Import with status `pending`, require manual resolution

**Why**: Guessing who paid is dangerous — it directly affects balances. Skipping loses the data. Importing as `pending` preserves the expense data while clearly marking it needs human input.

---

## 12. Balance Calculation: Credit/Debit Model

**Options considered**:
- Pairwise balance tracking (who owes whom per expense)
- Net balance per user (credit - debit)

**Decision**: Net balance per user with itemized breakdown available

**Why**: Aisha wants "one number per person" → net balance. Rohan wants "see exactly which expenses make that up" → itemized breakdown. The credit/debit model supports both. For each expense: payer gets credit = amount_inr, each participant gets debit = their share. Net = total credits - total debits.

---

## 13. Settlement Minimization: Greedy Algorithm

**Options considered**:
- All pairwise settlements
- Greedy (match largest creditor with largest debtor)
- Optimal minimum transfers (NP-hard in general)

**Decision**: Greedy algorithm

**Why**: For 6 people, greedy gives near-optimal results. The optimal solution is NP-hard for large groups but trivial differences for small ones. Greedy is O(n log n), easy to understand, and I can walk through it by hand in the interview.

---

## 14. Negative Amounts: Treat as Refund

**Options considered**:
- Reject negative amounts as errors
- Treat as refund/credit

**Decision**: Treat as refund — the payer gets credit back proportionally

**Why**: Row 26 "Parasailing refund -30 USD" is clearly a refund (description says so, amount is negative). Rejecting it would lose real financial data. The negative amount naturally reverses the original split when stored as a regular expense.

---

## 15. Guest Users: is_guest Flag

**Options considered**:
- Don't create user accounts for guests
- Create regular accounts
- Create with a guest flag

**Decision**: Create user with is_guest=True and default password

**Why**: The expense system needs a user FK for every participant. "Dev's friend Kabir" needs to be in ExpenseShare records. Creating a guest user with a flag lets the system work uniformly while clearly marking that Kabir isn't a real app user.

---

## 16. Rounding: ROUND_HALF_UP to 2 Decimal Places

**Options considered**:
- Python's default banker's rounding (ROUND_HALF_EVEN)
- Traditional rounding (ROUND_HALF_UP)
- No rounding (store full precision)

**Decision**: ROUND_HALF_UP to 2 decimal places

**Why**: People expect ₹10.005 to round to ₹10.01, not ₹10.00. Banker's rounding is mathematically fairer over large datasets but confusing for 6 flatmates. Two decimal places because Indian Rupees have paisa (1/100).

---

## 17. Deployment: Render with Monolith Architecture

**Options considered**:
- Separate services for frontend and backend (Vercel + Render)
- Single monolith on Render
- Docker container deployment

**Decision**: Single Render Web Service serving both Django API and React static build

**Why**: Simplest deployment model — Django serves the React build via WhiteNoise, so no separate frontend hosting needed. A single `build.sh` script handles both npm and pip installs. Avoids CORS complexity in production since frontend and API share the same origin. Free tier on Render is sufficient for a demo app.

---

## 18. Static Files: WhiteNoise

**Options considered**:
- Nginx reverse proxy
- Django's built-in static serving (DEBUG only)
- WhiteNoise middleware
- S3/CloudFront CDN

**Decision**: WhiteNoise middleware

**Why**: WhiteNoise serves static files efficiently from Django itself — no need for Nginx or a CDN. Perfect for Render's single-process deployment model. It also handles cache busting with hashed filenames via `CompressedManifestStaticFilesStorage`.

---

## 19. Anomaly Approval UX: Inline Correction

**Options considered**:
- Simple approve/reject buttons only
- Modal dialog for corrections
- Inline input fields with approve/reject

**Decision**: Inline input fields that appear based on anomaly type

**Why**: When an anomaly requires user input (e.g., `missing_payer` needs a name selected), a simple approve button isn't enough. Inline fields let the user see the anomaly context and provide the correction in the same view. Different anomaly types show different input controls — a text input for missing names, auto-corrected values displayed for date normalization, etc.
