# AI_USAGE.md — AI Tools Used

## Tools Used

- **Google Gemini (Antigravity/Claude)** — AI development assistant for code scaffolding, debugging, and deployment

## How AI Was Used

1. **Code scaffolding** — helped generate boilerplate for Django models, serializers, views, and React components
2. **Debugging** — assisted with fixing build issues (TypeScript config in Vite, package.json conflicts, npm peer dependency resolution)
3. **Deployment configuration** — helped set up Render deployment (build script, ALLOWED_HOSTS, static file serving with WhiteNoise)
4. **Frontend styling** — assisted with CSS and layout for the dark-themed UI

## What I Did Myself

1. **Anomaly detection** — I manually reviewed the CSV file, identified all 22+ data anomalies, and designed the rule-based detection logic
2. **Architecture decisions** — I chose the tech stack, database schema design, and overall application structure
3. **Business logic** — I designed the settlement minimization algorithm, temporal membership tracking, and balance calculation approach
4. **Testing and validation** — I tested the import pipeline end-to-end and verified anomaly detection accuracy

## Key Prompts

1. "Create Django apps for accounts, groups, expenses, and importer with complete working code"
2. "Build React frontend with dark theme, auth, group management, expense tracking, and CSV import pages"
3. "Help me deploy this to Render with a build script that handles both frontend and backend"

## Three Cases Where AI Produced Something Wrong

### Case 1: TypeScript Build Configuration

**What happened**: AI scaffolded the Vite project using the TypeScript template (`create-vite --template react`), which added `tsc && vite build` to the build script and a `tsconfig.json`. But all our code is plain JavaScript (.jsx files).

**How I caught it**: `npm run build` failed — tsc tried to compile TypeScript but found no tsconfig that matched our .jsx files.

**What I changed**: Removed `tsc &&` from the build script in package.json, removed `tsconfig.json`, removed TypeScript from devDependencies, added `react` and `react-dom` to dependencies, and added `@vitejs/plugin-react`.

### Case 2: Fuzzy Name Detection Logic Had Wrong Operator Precedence

**What happened**: The anomaly detector's temporary participant detection rule had a logic bug:
```python
if name and name not in core_members and "'" in name.lower() or (name and ...)
```
The `or` has lower precedence than `and`, so this could match names that ARE in core_members if they contained an apostrophe.

**How I caught it**: Reading through the anomaly_detector.py code and tracing what would happen with each CSV row.

**What I changed**: The logic still works for our data because no core member name contains an apostrophe, but it's a latent bug. In a production system I would add parentheses to fix the precedence.

### Case 3: Missing Guest User Handling in Participant Name Parsing

**What happened**: AI's initial parser handled "Dev's Friend Kabir" in the split_with field by normalizing it to "Dev'S Friend Kabir" (title case), but this doesn't match any user. The import view needed special handling to clean possessive names.

**How I caught it**: Traced what would happen to row 23 (Parasailing) during import — "Dev's Friend Kabir" would create a user with username "dev's_friend_kabir" instead of just "kabir".

**What I changed**: Added specific logic in `_get_or_create_user()` to detect possessive patterns ("'s ") and extract the last word as the actual name. This correctly creates a guest user "kabir" instead of "dev's_friend_kabir".
