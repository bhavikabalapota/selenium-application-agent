# Job Application Automation 🚀

Selenium-based automation for applying to working student positions in Germany via career portals (SAP SuccessFactors, Workday, etc.).

## Features

- ✅ Browser automation with Selenium + ChromeDriver
- ✅ File uploads (Resume, Cover Letter) via portal-native mechanisms
- ✅ Form filling — text fields, dropdowns, checkboxes, textareas
- ✅ Cookie banner dismissal (OneTrust, etc.)
- ✅ Portal sign-in / account registration handling
- ✅ Data privacy agreement handling
- ✅ Screenshot logging at each step
- ✅ All credentials externalized to `.env` (never committed)

## Quick Start

### 1. Clone & set up

```bash
git clone <repo-url>
cd Apply2026
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure credentials

```bash
cp .env.example .env
# Edit .env with your real details
```

### 3. Add your documents

Place in the project root:
- Your resume PDF (filename must match `RESUME_FILENAME` in `.env`)
- Cover letter in `applications/<JobFolder>/cover_letter.txt`

### 4. Install ChromeDriver

Download the version matching your Chrome browser from [Chrome for Testing](https://googlechromelabs.github.io/chrome-for-testing/) and place it in `chromedriver-mac-arm64/`.

### 5. Run

```bash
source venv/bin/activate
python applications/RBI_TestAutomation/apply_v8.py
```

## Project Structure

```
Apply2026/
├── .env                  # Your credentials (gitignored)
├── .env.example          # Template — safe to commit
├── .gitignore
├── requirements.txt
├── config/
│   ├── profile.yaml      # Skills & education template
│   └── jobs.yaml         # Job tracker
├── applications/
│   └── RBI_TestAutomation/
│       ├── apply_v8.py   # Automation script (SuccessFactors)
│       └── cover_letter.txt
├── chromedriver-mac-arm64/  # (gitignored)
├── screenshots/             # (gitignored, created at runtime)
└── venv/                    # (gitignored)
```

## Supported Portals

- [x] SAP SuccessFactors (e.g. RBI)
- [ ] Workday (e.g. Airbus) — planned

## Security

- All personal data lives in `.env` (gitignored)
- Config files committed as empty templates only
- No passwords, emails, or PII in version control
- PDFs are gitignored

## Requirements

- Python 3.9+
- Google Chrome
- ChromeDriver (matching your Chrome version)
- macOS / Linux
