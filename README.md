# 📞 Phone Book Web Application

A modern, responsive web application built with **Flask (Python 3)**, **MySQL**, **[Bulma CSS 1.0.2](https://bulma.io/)**, and **[DataTables.net 2.x](https://datatables.net/)**, with a modular **Playwright + Cucumber BDD** automated test suite.

---

## 📸 Application Screenshots

### 📇 Main Contacts Directory Screen
*Interactive DataTables with Bulma styling, side-by-side Category SearchPanes and Custom SearchBuilder, multi-format export buttons, summary stat cards, and instant search.*

![Main Contacts Directory Screen](./docs/screenshots/main-directory.png)

### 🎂 Centered Birthday Insights Pop-up Modal
*Triggered automatically upon adding or editing contacts with a Date of Birth, featuring live web historical facts and astrological star signs.*

![Birthday Insights Modal](./docs/screenshots/birthday-insights.png)

---

## ✨ Features

### 🎨 Bulma CSS Modern UI & Header Summary Bar
- Clean, accessible interface styled with **Bulma CSS (v1.0.2)** and official DataTables Bulma integration.
- Live header summary stat cards for **Total Contacts**, **Work**, **Family**, and **Friends & Others** that automatically update as contacts are added, recategorized, or deleted.
- Accessible color contrast, responsive navbar, and smooth modal overlays.

### 🎂 Centered Birthday Insights Pop-up
When a contact is added or edited with a **Date of Birth**, a modal pop-up immediately appears in the center of the screen featuring:
1. **Live Fun Facts from the Web**: Automatically discovers interesting historical events and milestones that occurred on that date via Wikipedia's "On This Day" REST API (`/feed/onthisday/selected/{MM}/{DD}`) with offline fallback.
2. **Next Fun Fact Button**: Dynamically cycles through multiple interesting historical facts on that day without reloading the page.
3. **Astrological Star Sign Facts**: Calculates the astrological sign, symbol (♈, ♉, ♊, etc.), date range, and personality traits.

### 📅 Date of Birth Field & Validation
- Persisted in MySQL as `date_of_birth DATE NULL`.
- Fully integrated across modals (Add Contact & Edit Contact), directory table columns, child row responsive containers, and card view modes.
- Robust validation: Enforces mandatory fields (`first_name`, `last_name`, `phone_number`), validates email format, enforces field length limits, allows optional fields (`email`, `date_of_birth`, `notes`), and validates `YYYY-MM-DD` calendar dates.

### ⚡ Advanced DataTables.net Features
- **Quick Inline Cell Editing**: Click any cell (`Name`, `Phone Number`, `Email`, `Date of Birth`, `Category`, or `Notes`) directly in the table to edit it in place (`Enter` or blur to save via `PUT /api/contacts/<id>`, `Escape` to cancel), while keeping the full **Edit Contact** modal form available.
- **Duplicate Contact Detection & Review Modal**: Automatically checks for duplicate `Name`, `Phone Number` (normalized digits), and `Email` records, displays an in-row `Duplicate` warning badge and live toolbar counter (`Duplicates`), and provides a grouped **Duplicate Contacts** modal with one-click table filtering.
- **Side-by-Side SearchPanes & SearchBuilder**: Combines one-click category filtering (**SearchPanes** via `top1Start`) with multi-condition custom queries (**SearchBuilder** + **DateTime** via `top1End`) in a single responsive layout row, each with its own toolbar toggle button.
- **Card View vs Table View**: Toggle seamlessly between standard tabular layout and a responsive multi-column CSS grid card view.
- **Responsive Layout**: On mobile and narrow viewports (`< 768px`), non-essential columns gracefully collapse into an expandable child row container (`.dtr-control`), with full editing capabilities preserved.
- **Export Capabilities**: Export directory data directly to **CSV**, **Excel**, **PDF**, **Print**, or copy to **Clipboard**.
- **Real-Time Search & Sorting**: Instant multi-field searching and column sorting.

### 🔌 RESTful API (`v1`)
All REST endpoints are mounted under **`/api/v1/...`** (with a backwards-compatible alias at `/api/...`) and return an `X-API-Version: v1` response header:
- `GET /api/v1/contacts`: Retrieve all contacts.
- `GET /api/v1/contacts/duplicates`: Retrieve grouped duplicate contacts across the fields enabled in the MySQL `settings` table (`Name`, `Phone Number`, `Email`, `Date of Birth`).
- `GET /api/v1/settings` & `PUT /api/v1/settings`: Retrieve or update customer database configuration settings (`settings_display_enabled`, `duplicates_enabled`, `duplicates_match_name`, `duplicates_match_phone`, `duplicates_match_email`, `duplicates_match_dob`).
- `POST /api/v1/contacts`: Create a new contact (validates required and known fields, returns contact ID, `dob_fact`, and `dob_details`).
- `PUT /api/v1/contacts/<id>`: Update an existing contact (validates required and known fields, returns updated `dob_details`).
- `DELETE /api/v1/contacts/<id>`: Delete an existing contact.
- `GET /api/v1/dob-facts?dob=YYYY-MM-DD`: Retrieve live Wikipedia events and star sign insights for any date (validates date format).

---

## 🚀 Quick Start

### 1. Configure MySQL Credentials
Edit `python/.env` (copy from `python/.env.example` if needed):

```ini
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_NAME=phonebook_db
PORT=5000
FLASK_DEBUG=1
```

### 2. Activate Virtual Environment & Start Server

From the project root:
```bash
venv/bin/python python/app.py
```
*(If `venv` needs to be initialized or rebuilt after a system Python upgrade: `python3 -m venv --system-site-packages --without-pip venv && venv/bin/python -m pip install -r python/requirements.txt`)*

### 3. Open in Browser
Visit **[http://localhost:5000](http://localhost:5000)** in your web browser.

---

## 🗄️ Database Architecture

The application automatically verifies and initializes the database schema and seeds initial sample records on startup:

```sql
CREATE TABLE IF NOT EXISTS `contacts` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `first_name` VARCHAR(100) NOT NULL,
    `last_name` VARCHAR(100) NOT NULL,
    `phone_number` VARCHAR(50) NOT NULL,
    `email` VARCHAR(150),
    `date_of_birth` DATE NULL,
    `category` VARCHAR(50) DEFAULT 'General',
    `notes` TEXT,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

SQL definitions and initial sample seed data are located in [`python/setup_db.sql`](./python/setup_db.sql) and [`python/sample_data.py`](./python/sample_data.py).

---

## 🧪 Automated Test Suites

The project includes two complementary automated testing suites under `playwright/`:
1. **Playwright REST API & Concurrency Suite** (Fast HTTP-level integration, contract, validation, security/boundary, and 10-user concurrency tests).
2. **Cucumber BDD End-to-End Suite** (Browser automation testing Bulma UI, DataTables, modals, summary stats, and responsive views).

### 1. REST API & Concurrency Test Suite (Playwright Test)

Located in [`playwright/tests/api/`](./playwright/tests/api/):

- **[`contacts-crud.spec.ts`](./playwright/tests/api/contacts-crud.spec.ts)**: Full `GET`, `POST`, `PUT`, and `DELETE` lifecycle verification on `/api/contacts`.
- **[`settings.spec.ts`](./playwright/tests/api/settings.spec.ts)**: Verification of `GET /api/settings` schema/metadata and `PUT /api/settings` boolean updates and persistence.
- **[`duplicates.spec.ts`](./playwright/tests/api/duplicates.spec.ts)**: Verification of `GET /api/contacts/duplicates` grouping across normalized Name, Phone Number, Email, and Date of Birth according to active database settings.
- **[`contacts-validation.spec.ts`](./playwright/tests/api/contacts-validation.spec.ts)**: Mandatory field checks, empty/whitespace rejection (`400`), optional field defaults, and non-existent ID handling (`404`).
- **[`dob-facts.spec.ts`](./playwright/tests/api/dob-facts.spec.ts)**: Star sign calculation, astrological symbols/traits, historical facts, and invalid date rejection (`400`) on `/api/dob-facts`.
- **[`contacts-security-boundary.spec.ts`](./playwright/tests/api/contacts-security-boundary.spec.ts)**: Calendar date validation (`2025-02-31`), `VARCHAR(100)` boundary enforcement, parameterized SQL injection defense, Unicode/`utf8mb4` fidelity, and safe script tag handling.
- **[`concurrency-perf.spec.ts`](./playwright/tests/api/concurrency-perf.spec.ts)**: 10 concurrent readers, 10 concurrent writers, 10 parallel full CRUD user lifecycles, and P95/average latency SLA checks.

### 2. Browser E2E BDD Suite (Cucumber + Playwright)

Located in [`playwright/features/`](./playwright/features/):

- **[`crud.feature`](./playwright/features/contacts/crud.feature)**: Directory loading, adding/editing contacts, inline cell editing, and delete confirmation dialog handling.
- **[`duplicates.feature`](./playwright/features/contacts/duplicates.feature)**: Database-settings-driven duplicate contact detection (`duplicates_enabled`, `duplicates_match_name`, `duplicates_match_phone`, `duplicates_match_email`, `duplicates_match_dob`), dynamically skipping or adapting assertions to match the active customer configuration.
- **[`settings.feature`](./playwright/features/contacts/settings.feature)**: Header **Settings** button visibility (`settings_display_enabled`), initial **Read-Only** modal view, entering **Editing** mode to toggle boolean settings, and verifying both cancelled and confirmed **Save Settings** prompts against live MySQL settings and page UI elements.
- **[`summary_stats.feature`](./playwright/features/contacts/summary_stats.feature)**: Header summary bar totals and category breakdown cards (`Total Contacts`, `Work`, `Family`, `Friends & Others`) across create, category-change, and delete flows.
- **[`search_builder.feature`](./playwright/features/contacts/search_builder.feature)**: Side-by-side **SearchPanes** and **SearchBuilder** layout, toolbar toggling, custom query conditions, and combined filtering.
- **[`dob_facts.feature`](./playwright/features/birthday-insights/dob_facts.feature)**: Centered Birthday Insights modal display, web facts cycling, and star signs.
- **[`field_validation.feature`](./playwright/features/contacts/field_validation.feature)**: UI modal form validation, column headers, and pre-populated edit fields.
- **[`responsive.feature`](./playwright/features/contacts/responsive.feature)**: Mobile responsive collapsing child rows (`500x800`) and CSS grid Card View.

---

### 🚀 Running the Tests

All Node packages and test runners live inside the `playwright/` folder:

```bash
cd playwright

# Run BOTH suites (API tests + Cucumber E2E tests)
npm test

# Run ONLY the fast Playwright API & Concurrency tests (~2 seconds)
npm run test:api

# Run ONLY the Cucumber browser BDD suite
npm run test:e2e

# Run browser tests with a visible browser window
npm run test:headed

# Run a single Cucumber feature file
npx cucumber-js features/contacts/summary_stats.feature

# Run Cucumber scenarios matching a specific tag (e.g. @colin)
npx cucumber-js --tags @colin

# Combine tags with boolean expressions
npx cucumber-js --tags "@smoke and not @wip"

# Generate & view HTML reports
npm run test:report         # Cucumber HTML report (reports/cucumber-report.html)
npm run test:api:report     # Playwright API HTML report (reports/playwright-html/index.html)
```

#### Pausing a BDD Test for Manual Inspection
Add the step `And the tests are paused for manual verification` anywhere in a `.feature` scenario to pause execution at that step. Running `npx cucumber-js` will automatically launch a headed browser and open the **Playwright Inspector** so you can inspect the live DOM and click **Resume** (`F8`) when finished.
