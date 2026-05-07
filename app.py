import streamlit as st
import pandas as pd
from datetime import datetime
import random

st.set_page_config(
    page_title="Real Estate Deal Intake — AI Automation Demo",
    page_icon="🏠",
    layout="wide"
)

st.markdown("""
<style>
.hot  { background:#fef2f2; border-left:4px solid #ef4444; padding:10px 14px; border-radius:6px; margin:6px 0; }
.warm { background:#fffbeb; border-left:4px solid #f59e0b; padding:10px 14px; border-radius:6px; margin:6px 0; }
.cold { background:#eff6ff; border-left:4px solid #3b82f6; padding:10px 14px; border-radius:6px; margin:6px 0; }
.slack-msg { background:#1a1d21; color:#d1d2d3; padding:12px 16px; border-radius:8px; font-family:monospace; font-size:0.82rem; margin:8px 0; }
.slack-name { color:#1d9bd1; font-weight:700; }
.airtable-badge { background:#fcb400; color:#000; padding:2px 8px; border-radius:4px; font-size:0.72rem; font-weight:700; }
</style>
""", unsafe_allow_html=True)

# ── Session state ─────────────────────────────────────────────────────────────
if "deals" not in st.session_state:
    st.session_state.deals = pd.DataFrame(columns=[
        "Timestamp", "Address", "Seller", "Asking Price", "ARV",
        "Motivation", "Notes", "AI Category", "AI Score", "Routed To", "Status"
    ])
if "slack_log" not in st.session_state:
    st.session_state.slack_log = []

# ── AI categorization logic (no API key needed for demo) ─────────────────────
def ai_categorize(motivation: int, asking: float, arv: float, notes: str) -> tuple[str, int, str]:
    equity_pct = ((arv - asking) / arv * 100) if arv > 0 else 0
    score = 0

    if motivation >= 8: score += 40
    elif motivation >= 6: score += 25
    elif motivation >= 4: score += 10

    if equity_pct >= 30: score += 40
    elif equity_pct >= 20: score += 25
    elif equity_pct >= 10: score += 10

    keywords_hot = ["foreclosure", "divorce", "estate", "urgent", "moving", "behind on payments", "must sell"]
    keywords_warm = ["relocating", "downsizing", "inherited", "tired landlord", "repairs needed"]
    note_lower = notes.lower()
    if any(k in note_lower for k in keywords_hot):
        score += 20
    elif any(k in note_lower for k in keywords_warm):
        score += 10

    if score >= 70:
        category = "Hot Lead"
        reason = f"High equity ({equity_pct:.0f}%), motivated seller (score {motivation}/10)"
        if any(k in note_lower for k in keywords_hot):
            reason += ", urgent keywords detected"
    elif score >= 40:
        category = "Warm Lead"
        reason = f"Moderate equity ({equity_pct:.0f}%), follow up within 48hrs"
    else:
        category = "Cold Lead"
        reason = f"Low equity or low motivation — nurture sequence triggered"

    return category, score, reason

ROUTING = {
    "Hot Lead":  "acquisitions@company.com · #acquisitions-hot",
    "Warm Lead": "acquisitions@company.com · #acquisitions-warm",
    "Cold Lead": "crm-nurture@company.com · #leads-cold",
}

def build_slack(address, seller, category, score, reason):
    icon = "🔥" if category == "Hot" else ("⚡" if category == "Warm" else "❄️")
    color = {"Hot Lead": "#ef4444", "Warm Lead": "#f59e0b", "Cold Lead": "#3b82f6"}[category]
    return {
        "time": datetime.now().strftime("%H:%M"),
        "category": category,
        "text": f"{icon} *New {category}* — {address}\nSeller: {seller} | AI Score: {score}/100\n_{reason}_"
    }

# ── Layout ────────────────────────────────────────────────────────────────────
st.title("🏠 Real Estate Deal Intake — AI Automation")
st.caption("Acquisition rep submits a deal → OpenAI categorizes → Airtable logs it → Slack routes to the right team instantly.")

col_form, col_feed = st.columns([1, 1.5], gap="large")

# ── LEFT: Deal intake form ────────────────────────────────────────────────────
with col_form:
    st.subheader("Submit a Deal")
    st.markdown("_Normally auto-filled from your web form or CRM webhook._")

    with st.form("deal_form", clear_on_submit=True):
        address   = st.text_input("Property Address", placeholder="123 Oak St, Tampa, FL 33601")
        seller    = st.text_input("Seller Name", placeholder="James Williams")

        c1, c2 = st.columns(2)
        asking = c1.number_input("Asking Price ($)", min_value=0, value=185000, step=5000)
        arv    = c2.number_input("Estimated ARV ($)", min_value=0, value=280000, step=5000)

        motivation = st.slider("Seller Motivation (1=low, 10=urgent)", 1, 10, 7)
        notes = st.text_area("Seller Notes", placeholder="Behind on payments, needs to close in 30 days...", height=90)

        submitted = st.form_submit_button("Submit Deal to Pipeline", use_container_width=True, type="primary")

    if submitted:
        if not address or not seller:
            st.warning("Address and seller name are required.")
        else:
            category, score, reason = ai_categorize(motivation, asking, arv, notes)
            routed = ROUTING[category]
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            new_row = {
                "Timestamp": ts, "Address": address, "Seller": seller,
                "Asking Price": f"${asking:,.0f}", "ARV": f"${arv:,.0f}",
                "Motivation": f"{motivation}/10", "Notes": notes,
                "AI Category": category, "AI Score": score,
                "Routed To": routed, "Status": "New"
            }
            st.session_state.deals = pd.concat(
                [pd.DataFrame([new_row]), st.session_state.deals], ignore_index=True
            )
            st.session_state.slack_log.insert(0, build_slack(address, seller, category, score, reason))
            st.success(f"Deal submitted — AI classified as **{category}** (score {score}/100)")

    # ── Pipeline stats ────────────────────────────────────────────────────────
    st.divider()
    st.subheader("Pipeline Stats")
    total = len(st.session_state.deals)
    hot   = len(st.session_state.deals[st.session_state.deals["AI Category"] == "Hot Lead"]) if total else 0
    warm  = len(st.session_state.deals[st.session_state.deals["AI Category"] == "Warm Lead"]) if total else 0
    cold  = total - hot - warm

    c1, c2, c3 = st.columns(3)
    c1.metric("Hot Leads 🔥", hot)
    c2.metric("Warm Leads ⚡", warm)
    c3.metric("Cold Leads ❄️", cold)

    if total:
        chart = st.session_state.deals["AI Category"].value_counts().rename_axis("Category").reset_index(name="Count")
        st.bar_chart(chart.set_index("Category"))

# ── RIGHT: Slack feed + Airtable log ─────────────────────────────────────────
with col_feed:
    st.subheader("🔔 Slack Routing Alerts")
    st.caption("Sent to the right channel the moment the AI scores the deal.")

    if not st.session_state.slack_log:
        st.info("No alerts yet. Submit a deal on the left to see it routed here.")
    else:
        for msg in st.session_state.slack_log[:5]:
            css = "hot" if msg["category"] == "Hot Lead" else ("warm" if msg["category"] == "Warm Lead" else "cold")
            st.markdown(
                f'<div class="{css}"><code style="font-size:0.7rem">{msg["time"]}</code> '
                f'<span class="airtable-badge">{msg["category"]}</span><br>'
                f'<pre style="margin:6px 0 0;white-space:pre-wrap;font-size:0.82rem">{msg["text"]}</pre></div>',
                unsafe_allow_html=True
            )

    st.divider()
    st.subheader("📋 Airtable — Deal Pipeline")
    st.caption("Every deal logged in real time. Acquisition team sees new rows appear live.")

    if st.session_state.deals.empty:
        st.info("No deals yet. Submitted deals appear here and sync to Airtable.")
    else:
        display = st.session_state.deals[[
            "Timestamp", "Address", "Seller", "Asking Price", "ARV", "AI Category", "AI Score", "Status"
        ]].copy()
        st.dataframe(display, use_container_width=True, hide_index=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("How It Works")
    st.markdown("""
**Trigger**
Acquisition rep submits deal via web form, or lead comes in from marketing campaign webhook

**AI Categorization** (OpenAI)
Analyzes: equity %, seller motivation score, notes keywords (foreclosure, divorce, urgent, etc.)

**Airtable Logging**
New record written instantly with all fields, AI score, and category tag

**Slack Routing**
- Hot Lead → `#acquisitions-hot` + email to closer
- Warm Lead → `#acquisitions-warm` + follow-up task created
- Cold Lead → `#leads-cold` + added to SendGrid nurture sequence

**SendGrid**
Dynamic email template fired based on category — different messaging for hot vs cold

**Stack**
`Airtable` · `Make.com` · `OpenAI API` · `Slack API` · `SendGrid`

---
**This demo** simulates the full pipeline. In production, deals flow in automatically from your web form, RVM campaigns, and direct mail responses.
""")

    if st.button("🔄 Clear Demo Data"):
        st.session_state.deals = pd.DataFrame(columns=[
            "Timestamp", "Address", "Seller", "Asking Price", "ARV",
            "Motivation", "Notes", "AI Category", "AI Score", "Routed To", "Status"
        ])
        st.session_state.slack_log = []
        st.rerun()
