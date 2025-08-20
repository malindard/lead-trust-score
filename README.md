
# Lead Trust Score + Smart Enrichment

A Streamlit web app to **prioritize B2B leads** by validating emails, enriching company websites, and computing an **explainable Trust Score (0–100)**.  
The project was built to *"improve an existing lead scraping website"*.

## 🔍 Problem Statement
Sales/BD teams often receive large scraped lead lists (from SaaSquatch, Apollo, Growjo, LinkedIn, etc.).  
These lists typically contain:
- Disposable or free mailbox emails
- Role-based contacts instead of decision makers
- Companies without a real website or irrelevant to ICP (Ideal Customer Profile)

Manually cleaning and prioritizing these lists is slow, repetitive, and inconsistent.  
**This tool automates the process and produces a ranked, explainable lead list.**

## ✅ What it does
- **Email validation**
  - Regex format check, MX record lookup
  - Detect free/disposable domains (gmail, yopmail, etc.)
  - Detect role accounts (`info@`, `sales@`, …)
  - Labels: Valid / Risky / Unknown
- **Website enrichment**
  - Check reachability & HTTPS
  - Extract main page text (Readability + BeautifulSoup fallback)
  - Simple keyword-based industry classification
- **Trust Score (0–100)**
  - Configurable weights (`config.py`)
  - Factors: email quality, seniority, function match, site signals, ICP keywords, region match
  - Explainable: each score includes `reasons` for transparency

## 📂 Project Structure

```bash
LEAD-TRUSTSCORER/
├── app/
│   ├── config.py        # Config: scoring weights, ICP mapping, domains
│   ├── email_utils.py   # Email validation (regex, MX, free/disposable/role)
│   ├── enrich.py        # Website fetch, text extraction, industry classification
│   ├── scorer.py        # Core Trust Score computation
│
├── data/                # Sample CSV
├── .gitignore           
├── README.md
├── requirements.txt
└── streamlit_app.py     # Main Streamlit UI entrypoint
```

## Quick start
```bash
# 1. Create virtual environment
python -m venv .venv 

# 2. Activate environment
# Windows
.venv\Scripts\activate
# Linux / MacOS
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the Streamlit app
streamlit run streamlit_app.py
```

### Workflow
1. Upload CSV of leads.
2. Choose Target Industry and Target State.
3. Set minimum Trust Score and hide free/role emails.
4. View prioritized leads and export as CSV.

### Upload a CSV with columns:
first_name, last_name, email, title, company_name, domain, state, industry, linkedin_url, website_url

## Config
See `app/config.py` for weights and token lists.
- SCORE_WEIGHTS: how much each signal contributes
- INDUSTRY_TO_ICP: mapping of industries → keywords + buyer functions
- FREE_MAILBOX_DOMAINS, DISPOSABLE_DOMAINS, ROLE_LOCALPARTS: reference sets

## Notes
- This demo uses only public web pages. No login-gated scraping.
- Internet access is required at runtime for enrichment (HTTP + DNS lookup).
