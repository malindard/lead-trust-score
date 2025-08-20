import streamlit as st
import pandas as pd
from app.config import AppConfig, INDUSTRY_TO_ICP
from app.enrich import fetch_site, extract_text, classify_industry
from app.scorer import score_row
from app.llm import draft_email

st.set_page_config(page_title="Lead Trust Score", layout="wide")
st.title("Lead Trust Score + Smart Enrichment")

# Sidebar controls
st.sidebar.markdown("### Targeting")
industry_choice = st.sidebar.selectbox(
    "Target industry", list(INDUSTRY_TO_ICP.keys()), index=0
)
target_state = st.sidebar.text_input("Target state (e.g., CA or New York)", "")
min_score = st.sidebar.slider("Min Trust Score", 0, 100, 70)
hide_role_free = st.sidebar.checkbox("Hide role/free mailboxes", True)
show_all = st.sidebar.checkbox("Show all leads (ignore Min Score)", False)

uploaded = st.file_uploader("Upload CSV", type=["csv"])
if not uploaded:
    st.info("Upload CSV with columns: company_name, domain, industry, state, contact_name, contact_title, contact_email, linkedin_url, website_url")
    st.stop()

# -----------------------
# Column normalization
# -----------------------
def first_nonempty(row: dict, candidates):
    for c in candidates:
        v = row.get(c)
        if isinstance(v, str) and v.strip():
            return v
    return ""

def normalize_row(r: dict) -> dict:
    out = dict(r)
    # Canonical fields the scorer expects:
    out["email"] = out.get("email") or first_nonempty(out, ["contact_email", "owner_email", "work_email", "Email"])
    out["title"] = out.get("title") or first_nonempty(out, ["contact_title", "job_title", "Title"])
    out["company_name"] = out.get("company_name") or first_nonempty(out, ["company", "organization", "Company"])
    out["domain"] = out.get("domain") or first_nonempty(out, ["website", "website_domain", "Domain", "Website"])
    out["state"] = out.get("state") or first_nonempty(out, ["region", "State", "Province"])
    out["industry"] = out.get("industry") or first_nonempty(out, ["sector", "Industry"])
    return out

# Read & basic dedupe
raw_df = pd.read_csv(uploaded).fillna("")
norm_rows = [normalize_row(r.to_dict()) for _, r in raw_df.iterrows()]
df = pd.DataFrame(norm_rows)

before = len(df)
if "email" in df.columns:
    df = df.drop_duplicates(subset=["email"], keep="first")
deduped = before - len(df)

# Config
icp_keywords_list, icp_functions_list = INDUSTRY_TO_ICP[industry_choice]

cfg = AppConfig(
    icp_keywords=[k.lower() for k in icp_keywords_list],
    icp_functions=[f.lower() for f in icp_functions_list],
    target_state=target_state.strip() or ""
)

# --- Process ALL rows (no filtering yet) ---
rows = []
for _, r in df.iterrows():
    domain = (r.get("domain") or "").strip()
    site = {"reachable": False, "https_ok": False, "text": "", "status_code": None}
    if domain:
        info = fetch_site(domain)
        text = extract_text(info.get("html","")) if info.get("html") else ""
        site = {"reachable": info["reachable"], "https_ok": info["https_ok"], "text": text, "status_code": info.get("status_code")}

    score, reasons, derived = score_row(
        r.to_dict(),
        site,
        cfg={
            "icp_keywords": cfg.icp_keywords,
            "icp_functions": cfg.icp_functions,
            "min_text_len": cfg.min_text_len,
            "target_state": cfg.target_state
        }
    )

    industry = r.get("industry") or classify_industry(site["text"])
    out = r.to_dict()
    out.update({k: v for k, v in derived.items() if k in out or k in ["email_status", "domain_status", "industry", "title_seniority", "is_generic_email"]})
    out["industry"] = industry
    out["trust_score"] = score
    out["score_reasons"] = "; ".join(reasons)
    rows.append(out)

# Full processed dataframe (all rows)
out_df_all = pd.DataFrame(rows)

# Optional view-only filter: hide role/free mailboxes
if hide_role_free and "email" in out_df_all.columns:
    role_mask = out_df_all["email"].str.contains(r"^(info|support|sales|hello|contact)@", case=False, regex=True, na=False)
    free_mask = out_df_all["email"].str.contains(r"@(gmail|outlook|yahoo|icloud|aol|proton)\.", case=False, regex=True, na=False)
    out_df_all = out_df_all[~(role_mask | free_mask)]

# Decide what to SHOW/EXPORT
out_df_view = out_df_all if show_all else out_df_all[out_df_all["trust_score"] >= min_score]
out_df_view = out_df_view.sort_values("trust_score", ascending=False)

# Summary metrics
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Rows (view)", len(out_df_view))
if "email_status" in out_df_view.columns and len(out_df_view) > 0:
    c2.metric("% Valid (view)", f"{(out_df_view['email_status'].eq('Valid').mean()*100):.0f}%")
c3.metric("Avg Score (view)", f"{out_df_view['trust_score'].mean():.0f}" if len(out_df_view) > 0 else "0")
c4.metric("# Deduped (initial)", deduped)
c5.metric("Min Score", min_score)

st.dataframe(out_df_view, use_container_width=True)

# Export csv
csv_bytes = out_df_view.to_csv(index=False).encode("utf-8")
st.download_button("Export CSV (current view)", data=csv_bytes, file_name="prioritized_leads.csv", mime="text/csv")

with st.expander("Details: counts (all rows vs view)"):
    st.write({
        "total_rows_all": int(len(out_df_all)),
        "valid_emails_all_%": float(out_df_all["email_status"].eq("Valid").mean()*100) if "email_status" in out_df_all.columns and len(out_df_all)>0 else None,
        "avg_score_all": float(out_df_all["trust_score"].mean()) if len(out_df_all)>0 else None,
        "rows_in_view": int(len(out_df_view))
    })

# Email draft
st.markdown("### Email draft (1-click)")
if len(out_df_view) == 0:
    st.info("No rows in view. Adjust filters or upload data.")
else:
    idx = st.selectbox(
        "Pick a lead",
        options=out_df_view.index.tolist(),
        format_func=lambda i: f"{out_df_view.loc[i].get('contact_name','(no name)')} @ {out_df_view.loc[i].get('company_name') or out_df_view.loc[i].get('domain')}"
    )
    style = st.selectbox("Tone", ["concise", "professional", "friendly", "punchy"], index=0)

    sel = out_df_view.loc[idx].to_dict()
    site_text = ""

    if st.button("Draft email"):
        with st.spinner("Drafting email..."):
            draft = draft_email(sel, site_text="", style=style)
        st.text_input("Subject", draft["subject"])
        st.text_area("Body", draft["body"], height=240)