"""UC HomePulse AI — Authentic Urban Company Mobile-App Prototype (Part 5 MVP).

Independent PM product-discovery prototype (no affiliation with Urban Company).
- True 430px mobile-app viewport styled after Urban Company's real mobile app.
- 100% customer-side: zero discounts/coupons, zero InstaHelp, zero partner ops,
  zero UC scraping or account actions, zero personal names.
"""

from __future__ import annotations

import copy
import importlib
import sys
from pathlib import Path
from typing import Any

import streamlit as st

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import agent_engine  # noqa: E402
import package_memory  # noqa: E402
import package_memory_ui  # noqa: E402

importlib.reload(package_memory)
importlib.reload(agent_engine)
importlib.reload(package_memory_ui)
CORE_CATEGORIES = agent_engine.CORE_CATEGORIES
DEMO_PERSONAS = agent_engine.DEMO_PERSONAS
build_smart_reentry_nudge = agent_engine.build_smart_reentry_nudge
get_api_key = agent_engine.get_api_key
get_contextual_service_tip = agent_engine.get_contextual_service_tip
run_homepulse_agent = agent_engine.run_homepulse_agent

CITY_OPTS = ["Bengaluru", "Mumbai", "Delhi NCR", "Hyderabad", "Pune", "Chennai", "Kolkata", "Other"]
HOUSEHOLD_OPTS = [
    "Working couple",
    "Family with kids",
    "Family with elderly parents",
    "Living alone",
    "Flatmates / Shared flat",
    "Other (describe below)",
]
HOME_SIZE_OPTS = ["1BHK / Studio Flat", "2-3BHK Apartment", "Independent House / Villa", "Shared Flat / Flatmates"]
MAID_OPTS = ["Yes (daily sweeping, mopping, dishes)", "Part-time / Weekly maid", "No daily maid"]
APPLIANCE_OPTS = [
    "AC", "RO Purifier", "Kitchen Chimney", "Geyser", "Washing Machine",
    "Sofa / Upholstery", "Modular Kitchen Cabinets", "Ceiling Fans & Lights", "Painted Interior Walls",
]
REMINDER_PREF_OPTS = [
    "Home-matched upkeep alerts (RO / AC / seasonal, zero coupon spam)",
    "Cross-category & clubbing tips before festivals or guests",
    "Past service record, scope & preferred pro alerts",
]
SEASON_OPTS = ["Regular Week", "Pre-Festival / Guests Coming", "Pre-Summer Heat", "Monsoon / Humidity", "Moving Into / Out of Flat"]


def render_profile_fields(hs: dict[str, Any], key_prefix: str) -> dict[str, Any]:
    """Shared non-invasive 3-question household setup form (blank by default on new profiles)."""
    is_done = bool(hs.get("profile_completed"))

    st.markdown("**1. Your household, city & daily cleaning help**")
    cur_city_idx = CITY_OPTS.index(hs["city"]) if (is_done and hs.get("city") in CITY_OPTS) else None
    new_city = st.selectbox("City", CITY_OPTS, index=cur_city_idx, placeholder="Select your city...", key=f"{key_prefix}_city")

    cur_hh_idx = HOUSEHOLD_OPTS.index(hs["household_type"]) if (is_done and hs.get("household_type") in HOUSEHOLD_OPTS) else None
    new_hh = st.selectbox("Who stays in your household?", HOUSEHOLD_OPTS, index=cur_hh_idx, placeholder="Select household type...", key=f"{key_prefix}_hh")

    cur_ht_idx = HOME_SIZE_OPTS.index(hs["home_type"]) if (is_done and hs.get("home_type") in HOME_SIZE_OPTS) else None
    new_ht = st.selectbox("Home Size", HOME_SIZE_OPTS, index=cur_ht_idx, placeholder="Select home size...", key=f"{key_prefix}_ht")

    cur_m_idx = MAID_OPTS.index(hs["daily_maid"]) if (is_done and hs.get("daily_maid") in MAID_OPTS) else None
    new_maid = st.selectbox("Regular Househelp / Maid?", MAID_OPTS, index=cur_m_idx, placeholder="Select maid status...", key=f"{key_prefix}_maid")
    new_hc = st.text_input(
        "Other / Custom household note (optional)",
        value=hs.get("home_custom_note", ""),
        placeholder="e.g., Pet dog, 2 balconies, recently shifted flat...",
        key=f"{key_prefix}_hc",
    )

    st.divider()
    st.markdown("**2. Major appliances & home surfaces**")
    def_apps = [a for a in hs.get("appliances", []) if a in APPLIANCE_OPTS]
    new_apps = st.multiselect("Select what you have at home", APPLIANCE_OPTS, default=def_apps, key=f"{key_prefix}_apps")
    new_ac = st.text_input(
        "Other / Custom appliance or trouble spot (optional)",
        value=hs.get("appliance_custom_note", ""),
        placeholder="e.g., 3-year-old RO purifier, damp bedroom wall, dishwasher...",
        key=f"{key_prefix}_ac",
    )

    st.divider()
    st.markdown("**3. What relevant alerts should bring you back (Zero Coupon Spam)?**")
    cur_p_idx = REMINDER_PREF_OPTS.index(hs["update_pref"]) if (is_done and hs.get("update_pref") in REMINDER_PREF_OPTS) else None
    new_pref = st.selectbox("Relevant Reminder Preference", REMINDER_PREF_OPTS, index=cur_p_idx, placeholder="Select reminder style...", key=f"{key_prefix}_pref")

    cur_s_idx = SEASON_OPTS.index(hs["season"]) if (is_done and hs.get("season") in SEASON_OPTS) else None
    new_season = st.selectbox("Current Home Context / Season", SEASON_OPTS, index=cur_s_idx, placeholder="Select current context...", key=f"{key_prefix}_season")
    new_pc = st.text_input(
        "Other / Custom preference (optional)",
        value=hs.get("update_custom_note", ""),
        placeholder="e.g., Weekend alerts only, never sales calls...",
        key=f"{key_prefix}_pc",
    )
    return {
        "city": new_city,
        "household_type": new_hh,
        "home_type": new_ht,
        "daily_maid": new_maid,
        "home_custom_note": new_hc.strip(),
        "appliances": new_apps,
        "appliance_custom_note": new_ac.strip(),
        "update_pref": new_pref,
        "season": new_season,
        "update_custom_note": new_pc.strip(),
    }


@st.dialog("👋 Personalize your home (3 quick taps)")
def open_home_setup_dialog() -> None:
    st.caption("Share 3 basic, non-invasive home details so we can recommend the right home service at the right time.")
    hs_cur = st.session_state["home_state"]
    with st.form("dialog_profile_form"):
        vals = render_profile_fields(hs_cur, "dlg")
        b1, b2 = st.columns(2)
        save_btn = b1.form_submit_button("💾 Save My Home", type="primary", use_container_width=True)
        skip_btn = b2.form_submit_button("Skip for now", use_container_width=True)
        if save_btn:
            if not vals["household_type"] or not vals["home_type"] or not vals["daily_maid"]:
                st.warning("Please select your Household Type, Home Size, and Maid status so HomePulse AI doesn't guess.")
            else:
                hs_cur["profile_completed"] = True
                hs_cur["profile_source"] = "user_edited_demo" if hs_cur.get("profile_source") in ("demo", "user_edited_demo") else "user"
                hs_cur["city"] = vals["city"] or "Not shared yet"
                hs_cur["household_type"] = vals["household_type"]
                hs_cur["home_type"] = vals["home_type"]
                hs_cur["daily_maid"] = vals["daily_maid"]
                hs_cur["home_custom_note"] = vals["home_custom_note"]
                hs_cur["appliances"] = vals["appliances"]
                hs_cur["appliance_custom_note"] = vals["appliance_custom_note"]
                hs_cur["update_pref"] = vals["update_pref"] or "Not shared yet"
                hs_cur["season"] = vals["season"] or "Not shared yet"
                hs_cur["update_custom_note"] = vals["update_custom_note"]
                st.rerun()
        elif skip_btn:
            st.rerun()

st.set_page_config(
    page_title="Urban Company · HomePulse AI",
    page_icon="🏠",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# Authentic Urban Company Mobile Phone Shell CSS (430px centered iPhone viewport)
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}

/* Soft outer studio canvas so the mobile phone stands out cleanly on desktop */
.stApp {
    background: #E8ECF2;
}

/* Constrain the main app canvas into an authentic 430px mobile phone frame (Streamlit 1.67+) */
[data-testid="stMainBlockContainer"],
section.main > div.block-container {
    max-width: 432px !important;
    width: 100% !important;
    margin: 2.2rem auto 2.5rem auto !important;
    padding: 0.85rem 0.9rem 1.4rem 0.9rem !important;
    background: #FFFFFF !important;
    color: #111827 !important;
    border-radius: 38px !important;
    border: 10px solid #111827 !important;
    box-shadow: 0 28px 65px rgba(15, 23, 42, 0.24) !important;
}
[data-testid="stMainBlockContainer"] p,
[data-testid="stMainBlockContainer"] label,
[data-testid="stMainBlockContainer"] li,
[data-testid="stMainBlockContainer"] [data-testid="stCaptionContainer"],
[data-testid="stMainBlockContainer"] [data-testid="stExpander"] summary {
    color: #111827;
}
[data-testid="stMainBlockContainer"] .uc-hero,
[data-testid="stMainBlockContainer"] .uc-hero *,
[data-testid="stMainBlockContainer"] div.stButton > button[kind="primary"],
[data-testid="stMainBlockContainer"] div.stButton > button[kind="primary"] * {
    color: #FFFFFF;
}
[data-testid="stHeader"] {
    background: transparent !important;
}

/* Keep buttons crisp, mobile-sized, and never clipped with ugly ellipsis */
div.stButton > button {
    border-radius: 14px !important;
    font-size: 0.78rem !important;
    font-weight: 600 !important;
    padding: 0.45rem 0.4rem !important;
    min-height: 2.35rem !important;
    border: 1px solid #E5E7EB !important;
    background: #F6F6F9 !important;
    color: #111827 !important;
    transition: all 0.14s ease !important;
}
div.stButton > button:hover {
    border-color: #6E42E5 !important;
    background: #F3EEFF !important;
    color: #4C1D95 !important;
}
div.stButton > button[kind="primary"] {
    background: #6E42E5 !important;
    border-color: #6E42E5 !important;
    color: #FFFFFF !important;
}
div.stButton > button[kind="primary"]:hover {
    background: #5B2ED6 !important;
    border-color: #5B2ED6 !important;
    color: #FFFFFF !important;
}
div.stButton > button p {
    white-space: normal !important;
    line-height: 1.2 !important;
    text-align: center !important;
    font-size: 0.75rem !important;
}

/* Phone notch & UC signature purple header */
.uc-phone-notch {
    width: 104px;
    height: 18px;
    background: #111827;
    border-radius: 999px;
    margin: 0 auto 0.55rem auto;
}
.uc-hero {
    background: linear-gradient(160deg, #7B5CE6 0%, #9376F0 100%);
    color: #FFFFFF;
    border-radius: 22px;
    padding: 0.85rem 0.95rem 1.0rem 0.95rem;
    margin-bottom: 0.85rem;
}
.uc-status-row {
    display: flex;
    justify-content: space-between;
    font-size: 0.72rem;
    font-weight: 700;
    opacity: 0.92;
    margin-bottom: 0.55rem;
}
.uc-loc-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 0.65rem;
}
.uc-loc-title { font-size: 0.95rem; font-weight: 800; letter-spacing: -0.01em; }
.uc-loc-sub { font-size: 0.75rem; color: #EDE9FE; }
.uc-avatar {
    width: 32px;
    height: 32px;
    border-radius: 50%;
    background: rgba(255,255,255,0.92);
    color: #1E293B;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 0.9rem;
    font-weight: 700;
}
.uc-search-fake {
    background: #FFFFFF;
    color: #64748B;
    border-radius: 999px;
    padding: 0.52rem 0.85rem;
    font-size: 0.82rem;
    margin-bottom: 0.75rem;
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.08);
}
.uc-hp-banner {
    background: rgba(15, 23, 42, 0.24);
    border: 1px solid rgba(255, 255, 255, 0.28);
    border-radius: 14px;
    padding: 0.65rem 0.8rem;
}
.uc-hp-banner-title { font-size: 0.86rem; font-weight: 700; color: #FFFFFF; margin-bottom: 0.15rem; }
.uc-hp-banner-sub { font-size: 0.74rem; color: #EDE9FE; line-height: 1.3; }

.uc-sec-hdr {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    margin: 0.85rem 0 0.4rem 0;
}
.uc-sec-title { font-size: 0.98rem; font-weight: 800; color: #111827; letter-spacing: -0.01em; }
.uc-sec-sub { font-size: 0.74rem; color: #64748B; margin-bottom: 0.45rem; }
.uc-sec-link { font-size: 0.76rem; font-weight: 600; color: #6E42E5; }

/* Mobile cards */
.m-card {
    background: #FFFFFF;
    border: 1px solid #E5E7EB;
    border-radius: 16px;
    padding: 0.85rem 0.9rem;
    margin-bottom: 0.65rem;
}
.m-card-violet {
    background: #FAF8FF;
    border: 1px solid #DDD6FE;
    border-left: 4px solid #6E42E5;
    border-radius: 16px;
    padding: 0.85rem 0.9rem;
    margin-bottom: 0.65rem;
}
.m-card-teal {
    background: #F0FDFA;
    border: 1px solid #99F6E4;
    border-left: 4px solid #0D9488;
    border-radius: 16px;
    padding: 0.85rem 0.9rem;
    margin-bottom: 0.65rem;
}
.m-card-amber {
    background: #FFFBEB;
    border: 1px solid #FDE68A;
    border-left: 4px solid #D97706;
    border-radius: 16px;
    padding: 0.85rem 0.9rem;
    margin-bottom: 0.65rem;
}
.m-pill {
    display: inline-block;
    padding: 0.16rem 0.55rem;
    border-radius: 999px;
    font-size: 0.68rem;
    font-weight: 700;
    margin-bottom: 0.35rem;
}
.pill-violet { background: #EDE9FE; color: #5B21B6; }
.pill-teal   { background: #CCFBF1; color: #115E59; }
.pill-amber  { background: #FEF3C7; color: #92400E; }
.pill-slate  { background: #F1F5F9; color: #334155; }

.m-h3 { font-size: 0.92rem; font-weight: 700; color: #0F172A; margin: 0 0 0.28rem 0; line-height: 1.28; }
.m-body { font-size: 0.81rem; color: #334155; line-height: 1.42; margin: 0 0 0.35rem 0; }
.m-small { font-size: 0.74rem; color: #64748B; line-height: 1.35; margin: 0.15rem 0; }

/* Rebook & Native compact strips */
.mini-strip {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 0.45rem;
    margin-bottom: 0.5rem;
}
.mini-tile {
    background: #F6F6F9;
    border: 1px solid #ECEEF2;
    border-radius: 14px;
    padding: 0.6rem 0.4rem;
    text-align: center;
}
.mini-tile-icon { font-size: 1.25rem; margin-bottom: 0.2rem; }
.mini-tile-txt { font-size: 0.68rem; font-weight: 600; color: #1E293B; line-height: 1.2; }

/* Bottom dock divider */
.uc-dock-wrap {
    margin-top: 1.0rem;
    padding-top: 0.65rem;
    border-top: 1px solid #E5E7EB;
}
.trace-stack {
    display: grid;
    grid-template-columns: 1fr;
    gap: 0.4rem;
    margin-bottom: 0.5rem;
}
.trace-row {
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 0.42rem 0.65rem;
    display: flex;
    justify-content: space-between;
    font-size: 0.75rem;
}
.trace-k { color: #64748B; font-weight: 600; }
.trace-v { color: #0F172A; font-weight: 700; text-align: right; }
.mentor-hint {
    text-align: center;
    font-size: 0.71rem;
    color: #64748B;
    margin-top: 0.45rem;
}
</style>
""",
    unsafe_allow_html=True,
)


def init_state(persona_key: str = "Start Fresh (Blank Home — Recommended)") -> None:
    base = copy.deepcopy(DEMO_PERSONAS[persona_key])
    st.session_state["persona_key"] = persona_key
    st.session_state["home_state"] = base
    st.session_state["active_screen"] = "UC Home"
    st.session_state["ai_mode"] = "ask"
    st.session_state["selected_category"] = "Cleaning & Pest Control"
    st.session_state["checkin_consent"] = None
    st.session_state["checkin_saved"] = False
    st.session_state["prefill_prompt"] = ""
    st.session_state["active_query"] = ""
    st.session_state["last_result"] = None
    st.session_state["telemetry"] = {
        "total_runs": 0,
        "tools": {
            "ask_clarifying_followup": 0,
            "advise_no_booking_needed": 0,
            "plan_smart_clubbing": 0,
            "recommend_cross_category_next": 0,
            "identify_issue_from_photo": 0,
        },
        "restraint_count": 0,
    }


if "home_state" not in st.session_state or st.session_state.get("persona_key") not in DEMO_PERSONAS:
    init_state()


def go_to_ai_with_prompt(prompt_text: str) -> None:
    st.session_state["prefill_prompt"] = prompt_text
    st.session_state["ai_mode"] = "ask"
    st.session_state["active_screen"] = "HomePulse AI"


def record_telemetry(result: dict[str, Any]) -> None:
    tel = st.session_state["telemetry"]
    tel["total_runs"] += 1
    tool = result.get("tool", "")
    if tool in tel["tools"]:
        tel["tools"][tool] += 1
    is_restraint = (
        tool == "advise_no_booking_needed"
        or (tool == "identify_issue_from_photo" and (result.get("args") or {}).get("book_club_or_skip") == "TRY_DIY_OR_SKIP")
    )
    if is_restraint:
        tel["restraint_count"] += 1


def render_agent_result(res: dict[str, Any], api_key: str = "") -> None:
    tool = res.get("tool", "")
    args = res.get("args") or {}
    model_used = res.get("model_used", "unknown")
    latency_ms = res.get("latency_ms", 0)

    if str(model_used).startswith("fallback"):
        st.info("Live Gemini API was temporarily busy — showing honest offline backup guidance below (see Agent Decision Trace for details).")

    if tool == "ask_clarifying_followup":
        st.markdown(
            f"""
<div class="m-card-violet">
  <span class="m-pill pill-violet">Smart Clarification &middot; Avoiding Blind Guesses</span>
  <div class="m-h3">{args.get('headline', 'A few quick checks before I recommend anything')}</div>
  <p class="m-body" style="margin:0;">{args.get('why_asking', 'Sharing these quick details lets me tell you honestly whether to book, club, or skip.')}</p>
</div>
""",
            unsafe_allow_html=True,
        )
        qs = (args.get("questions") or [])[:4]
        run_id = st.session_state["telemetry"]["total_runs"]
        with st.form(f"clarify_form_{run_id}"):
            collected: list[tuple[str, str, str]] = []
            for idx, qobj in enumerate(qs):
                q_txt = qobj.get("question", f"Question {idx + 1}")
                opts = list(qobj.get("options") or ["Not sure"])
                if "Other (type below)" not in opts:
                    opts.append("Other (type below)")
                st.markdown(f"**{idx + 1}. {q_txt}**")
                choice = st.radio(
                    f"Select answer for Q{idx + 1}",
                    opts,
                    key=f"cl_rad_{run_id}_{idx}",
                    label_visibility="collapsed",
                )
                custom = st.text_input(
                    f"Custom / Other note for Q{idx + 1} (optional)",
                    key=f"cl_txt_{run_id}_{idx}",
                    placeholder="Type anything specific (e.g., 3 years old, last serviced 10 months ago)...",
                    label_visibility="collapsed",
                )
                collected.append((q_txt, choice, custom))
                if idx < len(qs) - 1:
                    st.divider()

            if st.form_submit_button("✨ Submit Answers & Get Final Advice", type="primary", use_container_width=True):
                qa_pairs: list[tuple[str, str]] = []
                for q_txt, choice, custom in collected:
                    ans = custom.strip() if (custom.strip() and choice == "Other (type below)") else (
                        f"{choice} ({custom.strip()})" if custom.strip() else choice
                    )
                    qa_pairs.append((q_txt, ans))
                orig_q = st.session_state.get("active_query") or st.session_state.get("prefill_prompt") or "Advise on my home service need."
                with st.spinner("Using your exact answers to give a tailored recommendation..."):
                    final_res = run_homepulse_agent(
                        orig_q,
                        st.session_state["home_state"],
                        api_key,
                        followup_qa=qa_pairs,
                    )
                record_telemetry(final_res)
                final_res["ui_mode"] = "ask"
                st.session_state["last_result"] = final_res
                st.rerun()

    elif tool == "advise_no_booking_needed":
        vtype = args.get("verdict_type", "SKIP_NOT_NEEDED")
        badge_map = {
            "SKIP_NOT_NEEDED": "Honest Restraint · Skip Booking",
            "TRY_DIY_FIRST": "Try Quick DIY Check First",
            "SAVE_TO_CLUB_LATER": "Hold Off · Save to Club Later",
        }
        st.markdown(
            f"""
<div class="m-card-teal">
  <span class="m-pill pill-teal">{badge_map.get(vtype, 'No Booking Needed')}</span>
  <div class="m-h3">{args.get('headline', 'No booking needed right now')}</div>
  <p class="m-body">{args.get('plain_explanation', '')}</p>
  <p class="m-small"><strong>Next step:</strong> {args.get('diy_or_next_step', '')}</p>
</div>
""",
            unsafe_allow_html=True,
        )
        chore = (args.get("suggested_chore_to_save") or "").strip()
        if chore:
            if st.button(f"➕ Save '{chore}' to Pending Chores", use_container_width=True, key=f"save_chore_{st.session_state['telemetry']['total_runs']}"):
                if chore not in st.session_state["home_state"]["pending_chores"]:
                    st.session_state["home_state"]["pending_chores"].append(chore)
                    st.success(f"Saved '{chore}' to your Pending Chores list.")
                else:
                    st.info("Already in your Pending Chores list.")

    elif tool == "plan_smart_clubbing":
        rationale_txt = (args.get("clubbing_rationale") or "").strip()
        rat_html = f'<p class="m-body" style="margin:0.2rem 0 0 0;"><strong>Why club these:</strong> {rationale_txt}</p>' if rationale_txt else ""
        st.markdown(
            f"""
<div class="m-card-violet">
  <span class="m-pill pill-violet">Smart Clubbing Plan · Zero Discounts</span>
  <div class="m-h3">{args.get('headline', 'Relevant Services Worth Clubbing')}</div>
  {rat_html}
</div>
""",
            unsafe_allow_html=True,
        )
        for item in (args.get("recommended_club_items") or [])[:2]:
            st.markdown(
                f"""
<div class="m-card">
  <span class="m-pill pill-slate">{item.get('category', 'Core Service')}</span>
  <div class="m-h3">{item.get('service_name', '')}</div>
  <p class="m-body"><strong>Why this fits your home:</strong> {item.get('why_it_fits_your_home', '')}</p>
  <p class="m-small"><strong>Usually included:</strong> {item.get('usually_included', '')}</p>
  <p class="m-small"><strong>Usually extra:</strong> {item.get('usually_extra', '')}</p>
</div>
""",
                unsafe_allow_html=True,
            )
        st.markdown(
            f"""
<div class="m-card-teal">
  <p class="m-small" style="color:#0F172A;"><strong>Intentionally Skipped:</strong> {args.get('intentionally_skipped', '')}</p>
  <p class="m-small" style="color:#0F172A;"><strong>Before Pro Arrives:</strong> {args.get('before_pro_arrives_tip', '')}</p>
</div>
""",
            unsafe_allow_html=True,
        )

    elif tool == "recommend_cross_category_next":
        st.markdown(
            f"""
<div class="m-card-violet">
  <span class="m-pill pill-violet">History-Aware Next Service Ideas</span>
  <div class="m-h3">{args.get('headline', 'Relevant Gaps for Your Home')}</div>
</div>
""",
            unsafe_allow_html=True,
        )
        for item in (args.get("recommendations") or [])[:2]:
            st.markdown(
                f"""
<div class="m-card">
  <span class="m-pill pill-slate">{item.get('category', 'Core Service')}</span>
  <div class="m-h3">{item.get('service_name', '')}</div>
  <p class="m-body"><strong>Why now:</strong> {item.get('why_now', '')}</p>
  <p class="m-small"><strong>Usually included:</strong> {item.get('usually_included', '')}</p>
  <p class="m-small"><strong>Usually extra:</strong> {item.get('usually_extra', '')}</p>
</div>
""",
                unsafe_allow_html=True,
            )
        st.markdown(
            f"""
<div class="m-card-teal">
  <p class="m-small" style="color:#0F172A;"><strong>Intentionally Skipped (Zero Spam):</strong> {args.get('intentionally_skipped', '')}</p>
</div>
""",
            unsafe_allow_html=True,
        )

    elif tool == "identify_issue_from_photo":
        verdict = args.get("book_club_or_skip", "BOOK_STANDALONE")
        v_map = {
            "BOOK_STANDALONE": ("Photo Match · Worth Booking Directly", "pill-violet", "m-card-violet"),
            "CLUB_WITH_OTHER_TASKS": ("Photo Match · Best Clubbed With Other Chores", "pill-amber", "m-card-amber"),
            "TRY_DIY_OR_SKIP": ("Photo Check · Try Quick DIY / Skip Booking", "pill-teal", "m-card-teal"),
        }
        b_label, b_cls, c_cls = v_map.get(verdict, ("Photo Match Found", "pill-violet", "m-card-violet"))
        st.markdown(
            f"""
<div class="{c_cls}">
  <span class="m-pill {b_cls}">{b_label}</span>
  <div class="m-h3">{args.get('headline', 'Home Issue Identified')}</div>
  <p class="m-body"><strong>What the photo shows:</strong> {args.get('what_photo_shows', '')}</p>
  <p class="m-body"><strong>Matched UC Bucket:</strong> {args.get('matched_uc_category', '')} &rarr; <strong>{args.get('matched_service', '')}</strong></p>
</div>
<div class="m-card">
  <p class="m-small" style="color:#0F172A;"><strong>1. Safe Quick Check First:</strong> {args.get('safe_quick_check_first', '')}</p>
  <p class="m-small" style="color:#0F172A;"><strong>2. Smart Clubbing Idea:</strong> {args.get('smart_clubbing_idea', '')}</p>
  <p class="m-small"><strong>Usually included:</strong> {args.get('usually_included', '')}</p>
  <p class="m-small"><strong>Usually extra (confirm upfront):</strong> {args.get('usually_extra_to_confirm', '')}</p>
</div>
""",
            unsafe_allow_html=True,
        )
        if verdict in ("CLUB_WITH_OTHER_TASKS", "TRY_DIY_OR_SKIP"):
            svc = (args.get("matched_service") or "Photo home issue").strip()
            if st.button(f"➕ Save '{svc}' to Pending Chores", use_container_width=True, key=f"save_photo_{st.session_state['telemetry']['total_runs']}"):
                if svc not in st.session_state["home_state"]["pending_chores"]:
                    st.session_state["home_state"]["pending_chores"].append(svc)
                    st.success(f"Saved '{svc}' to your Pending Chores list.")

    # Render verbatim Included vs Excluded Services card when attached to a Package Memory response
    package_memory_ui.render_package_scope_card(res)

    # Compact mobile-friendly Agent Decision Trace (Part 7 Metrics for Mentors)
    with st.expander("🔍 Agent Decision Trace (Part 7 Audit)", expanded=False):
        signals = args.get("context_signals_used") or []
        non_nudge_fired = tool == "advise_no_booking_needed" or args.get("book_club_or_skip") == "TRY_DIY_OR_SKIP"
        restraint_str = "YES (Skip / Wait)" if non_nudge_fired else "No (Real Need)"
        st.markdown(
            f"""
<div class="trace-stack">
  <div class="trace-row"><span class="trace-k">Tool Chosen</span><span class="trace-v">{tool}</span></div>
  <div class="trace-row"><span class="trace-k">Non-Nudge Restraint</span><span class="trace-v">{restraint_str}</span></div>
  <div class="trace-row"><span class="trace-k">Model &amp; Speed</span><span class="trace-v">{model_used} &middot; {latency_ms}ms</span></div>
</div>
""",
            unsafe_allow_html=True,
        )
        st.caption("**Context Read:** " + (", ".join(signals) if signals else "Home profile & booking history"))
        st.caption("**Guardrails:** Zero discounts · Zero InstaHelp · Zero UC scraping/account actions.")


# =====================================================================
# COLLAPSIBLE SIDEBAR (Mentor Controls: Persona Switcher & Part 7 Telemetry)
# =====================================================================
with st.sidebar:
    st.markdown("### 🏠 Mentor & Tester Controls")
    st.caption("Switch household personas or build your own home to test HomePulse AI live.")

    persona_names = list(DEMO_PERSONAS.keys())
    chosen = st.selectbox(
        "Household Persona",
        persona_names,
        index=persona_names.index(st.session_state["persona_key"]),
    )
    if chosen != st.session_state["persona_key"]:
        init_state(chosen)
        st.rerun()

    hs = st.session_state["home_state"]
    st.divider()
    st.markdown("**Active Home Context**")
    src_code = hs.get("profile_source", "demo" if hs.get("profile_completed") else "blank")
    src_badge_map = {
        "blank": "⚪ Blank Profile (New User · Temporary Session)",
        "user": "✅ User-Provided Profile (Current Session)",
        "user_edited_demo": "✏️ Demo Preset (Edited by User)",
        "demo": "🎭 Demo Preset (Simulated Sample Data)",
    }
    st.caption(src_badge_map.get(src_code, "✅ Profile Active" if hs.get("profile_completed") else "⚪ Blank Profile (New User)"))
    st.markdown(
        f"- **Household:** {hs.get('household_type', 'Not shared yet')}\n"
        f"- **Home:** {hs['home_type']} ({hs['city']})\n"
        f"- **Daily Maid:** {hs['daily_maid']}\n"
        f"- **Season:** {hs['season']}\n"
        f"- **Alerts:** {hs.get('update_pref', '')}\n"
        f"- **Appliances ({len(hs['appliances'])}):** {', '.join(hs['appliances'][:4]) or 'None'}"
        + ("..." if len(hs["appliances"]) > 4 else "")
        + f"\n- **Past Bookings:** {len(hs['past_bookings'])}\n"
        + f"- **Pending Chores:** {len(hs['pending_chores'])}"
    )

    st.divider()
    st.markdown("**Part 7 Live Guardrail Telemetry**")
    tel = st.session_state["telemetry"]
    runs = tel["total_runs"]
    restraint_pct = f"{(tel['restraint_count'] / runs * 100):.0f}%" if runs else "0%"
    m1, m2 = st.columns(2)
    m1.metric("AI Queries", runs)
    m2.metric("Restraint %", restraint_pct)
    if runs > 0:
        st.caption(
            f"Clarify (`{tel['tools'].get('ask_clarifying_followup', 0)}`) · "
            f"Skip/Wait (`{tel['tools']['advise_no_booking_needed']}`) · "
            f"Club (`{tel['tools']['plan_smart_clubbing']}`) · "
            f"Next (`{tel['tools']['recommend_cross_category_next']}`) · "
            f"Photo (`{tel['tools']['identify_issue_from_photo']}`)"
        )

    st.divider()
    st.caption("Independent PM Prototype. Zero UC scraping, zero account actions, zero discounts, InstaHelp excluded.")


# =====================================================================
# PHONE NOTCH + ACTIVE SCREEN CONTENT
# =====================================================================
hs = st.session_state["home_state"]
active = st.session_state["active_screen"]

st.markdown('<div class="uc-phone-notch"></div>', unsafe_allow_html=True)

# ---------------------------------------------------------------------
# SCREEN 1: AUTHENTIC URBAN COMPANY MOBILE HOME SCREEN
# ---------------------------------------------------------------------
if active == "UC Home":
    # Purple UC Mobile Header with quiet HomePulse AI entry card (replaces noisy InstaHelp promo!)
    hdr_city = hs["city"] if (hs.get("city") and hs["city"] != "Not shared yet") else "Location not set"
    if not hs.get("profile_completed"):
        hdr_sub = "Blank Profile &bull; New User (Zero Assumptions)"
    else:
        season_disp = hs["season"] if (hs.get("season") and hs["season"] != "Not shared yet") else "General Upkeep"
        hdr_sub = f"{hs['home_type']} &bull; {season_disp}"
    st.markdown(
        f"""
<div class="uc-hero">
  <div class="uc-status-row"><span>9:41</span><span>5G &nbsp; 🔋 88%</span></div>
  <div class="uc-loc-row">
    <div>
      <div class="uc-loc-title">Home &middot; {hdr_city} &#9662;</div>
      <div class="uc-loc-sub">{hdr_sub}</div>
    </div>
    <div class="uc-avatar">👤</div>
  </div>
  <div class="uc-search-fake">🔍 &nbsp; Search for a service</div>
  <div class="uc-hp-banner">
    <div class="uc-hp-banner-title">✨ HomePulse AI &middot; Smart Home Helper</div>
    <div class="uc-hp-banner-sub">Not a chatbot or promo banner. Tap below only when you want tailored clubbing advice or photo-to-service matching.</div>
  </div>
</div>
""",
        unsafe_allow_html=True,
    )

    h_cta1, h_cta2 = st.columns(2)
    with h_cta1:
        if st.button("✨ Ask HomePulse AI", type="primary", use_container_width=True, key="hero_ask"):
            st.session_state["ai_mode"] = "ask"
            st.session_state["active_screen"] = "HomePulse AI"
            st.rerun()
    with h_cta2:
        if st.button("📷 Snap Home Issue", use_container_width=True, key="hero_snap"):
            st.session_state["ai_mode"] = "photo"
            st.session_state["active_screen"] = "HomePulse AI"
            st.rerun()

    if not hs.get("profile_completed"):
        st.markdown(
            """
<div class="m-card-amber">
  <span class="m-pill pill-amber">👋 Personalize Your Home &middot; 15 Sec</span>
  <div class="m-h3">Quickly tell us about your household</div>
  <p class="m-body" style="margin:0;">Right now Urban Company knows nothing about your home (zero hidden assumptions). Share 3 basic, non-invasive details so HomePulse AI tailors services and smart reminders to <strong>your</strong> house.</p>
</div>
""",
            unsafe_allow_html=True,
        )
        ob1, ob2 = st.columns(2)
        with ob1:
            if st.button("✨ Set Up My Home", type="primary", use_container_width=True, key="onboard_setup"):
                open_home_setup_dialog()
        with ob2:
            if st.button("👀 Try Demo Home", use_container_width=True, key="onboard_demo"):
                init_state("Demo A: Lapsed Cleaning (2BHK · 110d ago)")
                st.rerun()
    else:
        nudge = build_smart_reentry_nudge(hs)
        st.markdown(
            f"""
<div class="m-card-violet">
  <span class="m-pill pill-violet">🔔 Smart Day-45 Re-Entry Alert Preview &middot; Zero Coupons</span>
  <div class="m-h3">{nudge['title']}</div>
  <p class="m-body" style="margin:0;">{nudge['body']}</p>
</div>
""",
            unsafe_allow_html=True,
        )
        n1, n2 = st.columns([2.2, 1.3])
        with n1:
            if st.button("✨ Open This Check-In in HomePulse AI", type="primary", use_container_width=True, key="open_nudge_ai"):
                go_to_ai_with_prompt(nudge["prompt"])
                st.rerun()
        with n2:
            if st.button("✏️ Edit Home", use_container_width=True, key="home_edit_dlg"):
                open_home_setup_dialog()

    # Exact UC 4-column x 2-row Core Category Grid (InstaHelp excluded per brief!)
    st.markdown('<div class="uc-sec-hdr"><span class="uc-sec-title">Explore core services</span><span class="uc-sec-link">Tap to preview</span></div>', unsafe_allow_html=True)

    grid_tiles = [
        ("💆‍♀️", "Women's\nSalon & Spa", "Women's Salon & Spa"),
        ("✂️", "Men's Salon\n& Massage", "Men's Salon & Massage"),
        ("🧹", "Cleaning &\nPest Control", "Cleaning & Pest Control"),
        ("❄️", "AC & Appliance\nRepair", "AC & Appliance Repair"),
        ("🔧", "Electrician &\nPlumber", "Electrician, Plumber & Carpenter"),
        ("🎨", "Painting &\nUpgrade", "Painting & Upgrade"),
        ("🧱", "Wall\nMakeover", "Wall Makeover"),
        ("✨", "HomePulse\nAI Helper", "__AI__"),
    ]
    for row_start in (0, 4):
        cols = st.columns(4)
        for i in range(4):
            icon, short_lbl, cat_key = grid_tiles[row_start + i]
            is_sel = st.session_state["selected_category"] == cat_key
            with cols[i]:
                if st.button(
                    f"{icon}\n{short_lbl}",
                    use_container_width=True,
                    type="primary" if is_sel else "secondary",
                    key=f"uc_grid_{row_start}_{i}",
                ):
                    if cat_key == "__AI__":
                        st.session_state["active_screen"] = "HomePulse AI"
                    else:
                        st.session_state["selected_category"] = cat_key
                    st.rerun()

    # Contextual HomePulse Recommendation Card (#5 — tailored to selected UC bucket!)
    sel_cat = st.session_state["selected_category"]
    if sel_cat not in CORE_CATEGORIES:
        sel_cat = "Cleaning & Pest Control"
    tip = get_contextual_service_tip(sel_cat, hs)
    cat_info = CORE_CATEGORIES[sel_cat]

    tone_cls = {"skip": "m-card-teal", "club": "m-card-violet", "photo": "m-card-amber"}.get(tip["badge_tone"], "m-card")
    pill_cls = {"skip": "pill-teal", "club": "pill-violet", "photo": "pill-amber"}.get(tip["badge_tone"], "pill-slate")

    st.markdown(
        f"""
<div class="{tone_cls}">
  <span class="m-pill {pill_cls}">For Your Home &middot; {tip['badge']}</span>
  <div class="m-h3">{cat_info['icon']} {sel_cat}</div>
  <p class="m-body">{tip['message']}</p>
  <p class="m-small"><strong>Sub-buckets:</strong> {' &bull; '.join(cat_info.get('sub_buckets', []))}</p>
  <p class="m-small"><strong>Scope check:</strong> {tip['club_idea']}</p>
</div>
""",
        unsafe_allow_html=True,
    )

    if st.button(f"✨ Ask HomePulse About {sel_cat}", type="primary", use_container_width=True, key="ask_sel_cat"):
        go_to_ai_with_prompt(tip["suggested_prompt"])
        st.rerun()

    # Authentic UC Home Sections matching user's real screenshots (Rebook + Cleaning essentials + Repairs + Native)
    if hs.get("past_bookings"):
        st.markdown('<div class="uc-sec-hdr"><span class="uc-sec-title">Rebook services</span><span class="uc-sec-link">From Home Memory</span></div>', unsafe_allow_html=True)
        r_cols = st.columns(2)
        for idx, b in enumerate(hs["past_bookings"][:2]):
            with r_cols[idx]:
                st.markdown(
                    f"""
<div class="m-card" style="padding:0.65rem 0.7rem;">
  <span class="m-pill pill-slate">{b['days_ago']}d ago</span>
  <div class="m-h3" style="font-size:0.82rem;">{b['service']}</div>
  <p class="m-small">{b['category']}</p>
</div>
""",
                    unsafe_allow_html=True,
                )

    st.markdown('<div class="uc-sec-hdr"><span class="uc-sec-title">Cleaning essentials</span><span class="uc-sec-link">Sub-buckets</span></div>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        if st.button("🚿 Bathroom & Kitchen\nCleaning", use_container_width=True, key="sub_bath"):
            go_to_ai_with_prompt("I'm considering Bathroom & Kitchen Cleaning. Based on my past bookings and home setup, is this needed right now and what is included vs extra?")
            st.rerun()
    with c2:
        if st.button("🛋️ Full Home & Sofa\nDeep Cleaning", use_container_width=True, key="sub_full"):
            go_to_ai_with_prompt("I'm planning Full Home or Living Room Deep Cleaning soon. What related cross-category services make sense to club with it, and what should I skip?")
            st.rerun()

    st.markdown('<div class="uc-sec-hdr"><span class="uc-sec-title">Home repairs & appliances</span><span class="uc-sec-link">Quick triage</span></div>', unsafe_allow_html=True)
    r1, r2 = st.columns(2)
    with r1:
        if st.button("🚰 Tap, Switch &\nSmall Fixes", use_container_width=True, key="sub_tap"):
            go_to_ai_with_prompt("Just one kitchen tap is dripping slowly. Should I book Urban Company right now just for this?")
            st.rerun()
    with r2:
        if st.button("🫧 Washing Machine,\nRO & Geyser", use_container_width=True, key="sub_app"):
            go_to_ai_with_prompt("Based on my appliances and booking history, do any of my appliances need preventive servicing right now or should I wait?")
            st.rerun()

    st.markdown(
        """
<div class="uc-sec-hdr"><span class="uc-sec-title">Native Smart Products</span></div>
<div class="mini-strip">
  <div class="mini-tile"><div class="mini-tile-icon">💧</div><div class="mini-tile-txt">Native Water Purifier</div></div>
  <div class="mini-tile"><div class="mini-tile-icon">🔐</div><div class="mini-tile-txt">Native Smart Lock</div></div>
  <div class="mini-tile"><div class="mini-tile-icon">❄️</div><div class="mini-tile-txt">Native Air Conditioner</div></div>
</div>
""",
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------
# SCREEN 2: POST-BOOKING FEEDBACK & VOLUNTARY 3-QUESTION HOME CHECK-IN
# ---------------------------------------------------------------------
elif active == "Post-Booking Check-In":
    st.markdown(
        """
<div class="uc-hero" style="padding:0.75rem 0.95rem;">
  <div class="uc-status-row"><span>9:41</span><span>5G &nbsp; 🔋 88%</span></div>
  <div class="uc-loc-title">⭐ Post-Booking Check-In (Simulated)</div>
  <div class="uc-loc-sub">Example: Right after completing Full Home Deep Cleaning</div>
</div>
""",
        unsafe_allow_html=True,
    )

    st.markdown('<div class="m-card"><div class="m-h3">How did your cleaning visit go?</div><p class="m-small">Simulated post-booking moment: Today UC only asks for Phone, Name, Email, DOB & Anniversary — zero home context.</p></div>', unsafe_allow_html=True)
    rating = st.slider("Service Rating", 1, 5, 5, format="%d ★")
    if rating >= 4:
        st.caption(f"Rated **{rating} ★** — Smooth booking completed.")
    elif rating == 3:
        st.caption("Rated **3 ★** — Finished okay with minor hassles.")
    else:
        st.caption(f"Rated **{rating} ★** — Sorry this visit had friction. HomePulse will focus on clear scope & zero spam.")

    st.markdown(
        """
<div class="m-card-violet">
  <span class="m-pill pill-violet">Voluntary Opt-In &middot; Tailored to Your Home</span>
  <div class="m-h3">Share 3 quick home details so we can recommend the right service at the right time?</div>
  <p class="m-body" style="margin:0;">Just your basic home setup and appliances — takes 15 seconds, never invasive personal questions.</p>
</div>
""",
        unsafe_allow_html=True,
    )

    cy, cn = st.columns(2)
    with cy:
        if st.button("✅ Yes, takes 15 sec", type="primary", use_container_width=True):
            st.session_state["checkin_consent"] = "yes"
            st.session_state["checkin_saved"] = False
            st.rerun()
    with cn:
        if st.button("🔕 No, leave me alone", use_container_width=True):
            st.session_state["checkin_consent"] = "no"
            st.session_state["checkin_saved"] = False
            st.rerun()

    if st.session_state["checkin_consent"] == "no":
        st.markdown(
            """
<div class="m-card-teal">
  <div class="m-h3">Respected — zero follow-up nudges.</div>
  <p class="m-body" style="margin:0;">No pop-ups and no promotional notifications. You can open HomePulse AI voluntarily anytime from the home screen.</p>
</div>
""",
            unsafe_allow_html=True,
        )

    elif st.session_state["checkin_consent"] == "yes":
        st.markdown("**3 Quick Home Questions** *(every question includes an Other / Custom input)*")
        with st.form("mobile_profile_form"):
            vals = render_profile_fields(hs, "chk")
            if st.form_submit_button("💾 Save Home Profile", type="primary", use_container_width=True):
                if not vals["household_type"] or not vals["home_type"] or not vals["daily_maid"]:
                    st.warning("Please select your Household Type, Home Size, and Maid status first.")
                else:
                    hs["profile_completed"] = True
                    hs["profile_source"] = "user_edited_demo" if hs.get("profile_source") in ("demo", "user_edited_demo") else "user"
                    hs["city"] = vals["city"] or "Not shared yet"
                    hs["household_type"] = vals["household_type"]
                    hs["home_type"] = vals["home_type"]
                    hs["daily_maid"] = vals["daily_maid"]
                    hs["home_custom_note"] = vals["home_custom_note"]
                    hs["appliances"] = vals["appliances"]
                    hs["appliance_custom_note"] = vals["appliance_custom_note"]
                    hs["update_pref"] = vals["update_pref"] or "Not shared yet"
                    hs["season"] = vals["season"] or "Not shared yet"
                    hs["update_custom_note"] = vals["update_custom_note"]
                    if not hs["past_bookings"]:
                        hs["past_bookings"].append(
                            {
                                "category": "Cleaning & Pest Control",
                                "service": "Full Home Deep Cleaning (Rated Check-In)",
                                "days_ago": 1,
                                "included_note": "Standard machine deep clean.",
                                "excluded_note": "Cabinet interiors & heavy chimney grease excluded.",
                                "pro_note": f"Rated {rating} ★ during post-booking check-in.",
                            }
                        )
                    st.session_state["checkin_saved"] = True
                    st.rerun()

        if st.session_state.get("checkin_saved"):
            st.success("Saved! HomePulse AI now personalizes recommendations & smart zero-coupon alerts to your home.")
            if st.button("✨ View Personalized Home Advice", type="primary", use_container_width=True):
                go_to_ai_with_prompt(
                    "I just shared my Home Profile after Home Cleaning. Based on my household type, appliances, custom notes, and past bookings, what 1–2 cross-category services actually make sense next, and what should I skip?"
                )
                st.rerun()


# ---------------------------------------------------------------------
# SCREEN 3: HOMEPULSE AI HELPER (Text + Photo Vision Upload)
# ---------------------------------------------------------------------
elif active == "HomePulse AI":
    st.markdown(
        f"""
<div class="uc-hero" style="padding:0.75rem 0.95rem;">
  <div class="uc-status-row"><span>9:41</span><span>5G &nbsp; 🔋 88%</span></div>
  <div class="uc-loc-title">✨ HomePulse AI Helper</div>
  <div class="uc-loc-sub">Pull-based &bull; {hs['home_type']} &bull; Daily Maid: {hs['daily_maid'].split('(')[0].strip()}</div>
</div>
""",
        unsafe_allow_html=True,
    )

    api_key = get_api_key(st.secrets if hasattr(st, "secrets") else None)

    # Transparent Home Context strip so users ALWAYS see & edit what the AI knows!
    ctx_l, ctx_r = st.columns([3.1, 1.4])
    with ctx_l:
        src_code = hs.get("profile_source", "demo" if hs.get("profile_completed") else "blank")
        if hs.get("profile_completed"):
            apps_short = ", ".join(hs["appliances"][:4]) + ("..." if len(hs["appliances"]) > 4 else "")
            src_prefix = "🎭 **Demo Preset:**" if src_code == "demo" else ("✏️ **Edited Demo:**" if src_code == "user_edited_demo" else "🏠 **Your Profile:**")
            st.caption(f"{src_prefix} {hs.get('household_type', '')} · {hs['home_type']} · Maid: {hs['daily_maid'].split('(')[0].strip()} · Appliances: {apps_short or 'None'}")
        else:
            st.caption("⚪ **Blank Profile (New User):** AI has zero pre-existing household data or assumptions. Set up your home or ask directly: AI will ask quick clarifying questions first.")
    with ctx_r:
        btn_lbl = "✏️ Edit Home" if hs.get("profile_completed") else "✨ Set Up Home"
        if st.button(btn_lbl, use_container_width=True, key="edit_home_inline"):
            open_home_setup_dialog()

    # Explicit 2-button mode switch so 'Snap Home Issue' lands directly in Photo mode!
    cur_mode = st.session_state.get("ai_mode", "ask")
    m_btn1, m_btn2 = st.columns(2)
    with m_btn1:
        if st.button("💬 Ask / Plan Service", type="primary" if cur_mode == "ask" else "secondary", use_container_width=True, key="mode_ask"):
            st.session_state["ai_mode"] = "ask"
            st.rerun()
    with m_btn2:
        if st.button("📷 Snap Home Issue", type="primary" if cur_mode == "photo" else "secondary", use_container_width=True, key="mode_photo"):
            st.session_state["ai_mode"] = "photo"
            st.rerun()

    if cur_mode == "ask":
        st.caption("Tap a real scenario or describe your own home & appliances:")
        q1, q2 = st.columns(2)
        quick_prompts = [
            ("💧 3-Yr-Old RO / AC Check", "I have a 3-year-old water purifier and 2 ACs at home. Does AC & Appliance Repair make sense for me right now?"),
            ("🎉 Club With Deep Clean", "I'm booking living room deep cleaning next week before guests arrive. What other related cross-category services make sense to club with it, and what should I skip?"),
            ("🚰 1 Dripping Tap — Worth It?", "Just one kitchen tap is dripping slowly. Should I book Urban Company right now just for this?"),
            ("🛡️ Cleaned 30d Ago — Skip?", "I already did full home cleaning 30 days ago and I have a daily maid. Do I really need to book any cleaning service right now?"),
        ]
        for idx, (lbl, ptxt) in enumerate(quick_prompts):
            target_col = q1 if idx % 2 == 0 else q2
            if target_col.button(lbl, use_container_width=True, key=f"mqp_{idx}"):
                st.session_state["prefill_prompt"] = ptxt
                st.rerun()

        user_q = st.text_area(
            "What do you need help deciding?",
            value=st.session_state.get("prefill_prompt", ""),
            height=82,
            placeholder="e.g., I have a 3-year-old RO purifier and 2 ACs — should I get them serviced? Or: guests coming Friday...",
        )

        if st.button("✨ Get Honest AI Guidance", type="primary", use_container_width=True, key="m_run_text"):
            if not user_q.strip():
                st.warning("Type a short question or tap a scenario above.")
            else:
                st.session_state["active_query"] = user_q.strip()
                with st.spinner("Checking your Home Profile & preparing honest guidance..."):
                    res = run_homepulse_agent(user_q.strip(), hs, api_key)
                record_telemetry(res)
                res["ui_mode"] = "ask"
                st.session_state["last_result"] = res
                st.rerun()

    else:
        st.markdown(
            """
<div class="m-card-amber">
  <span class="m-pill pill-amber">Photo-to-Service Match (Gemini Vision)</span>
  <div class="m-h3">Not sure which UC bucket fits an issue? Snap a photo!</div>
  <p class="m-small">Great for peeling wall paint/putty, damp patches, leaky taps, greasy chimneys, or dusty ACs. AI matches the exact UC category, checks safe DIY first, and advises Book, Club, or Skip.</p>
</div>
""",
            unsafe_allow_html=True,
        )
        uploaded_img = st.file_uploader("Upload home issue photo (JPG / PNG)", type=["jpg", "jpeg", "png"])
        photo_note = st.text_input("Optional 1-line note", placeholder="e.g., Wall putty peeling near balcony after rain...")
        if uploaded_img is not None:
            st.image(uploaded_img, caption="Uploaded home photo", use_container_width=True)
            if st.button("🔍 Inspect Photo & Match Service", type="primary", use_container_width=True, key="m_run_photo"):
                img_bytes = uploaded_img.getvalue()
                mime = uploaded_img.type or "image/jpeg"
                q_text = photo_note.strip() or (
                    "Inspect this photo of my home issue. Tell me what is visible, which exact Urban Company core "
                    "category handles it, a safe quick check first, what is usually included vs extra, and whether to book, club, or skip."
                )
                with st.spinner("Inspecting photo with Gemini Vision..."):
                    res = run_homepulse_agent(q_text, hs, api_key, image_bytes=img_bytes, image_mime=mime)
                record_telemetry(res)
                res["ui_mode"] = "photo"
                st.session_state["last_result"] = res
                st.rerun()

    last_res = st.session_state.get("last_result")
    if last_res and last_res.get("ui_mode", "ask") == cur_mode:
        st.divider()
        render_agent_result(last_res, api_key=api_key)


# ---------------------------------------------------------------------
# SCREEN 4: MY HOME MEMORY (Past Bookings + Pending Small Chores)
# ---------------------------------------------------------------------
elif active == "My Home Memory":
    st.markdown(
        """
<div class="uc-hero" style="padding:0.75rem 0.95rem;">
  <div class="uc-status-row"><span>9:41</span><span>5G &nbsp; 🔋 88%</span></div>
  <div class="uc-loc-title">📋 My Home Memory</div>
  <div class="uc-loc-sub">Customer-owned booking scope log &amp; small-chores clubbing list</div>
</div>
""",
        unsafe_allow_html=True,
    )

    st.markdown('<div class="uc-sec-hdr"><span class="uc-sec-title">Past completed bookings</span></div>', unsafe_allow_html=True)
    if not hs["past_bookings"]:
        st.info("No past bookings logged yet.")
    for b in hs["past_bookings"]:
        st.markdown(
            f"""
<div class="m-card">
  <span class="m-pill pill-slate">{b['category']} &middot; {b['days_ago']}d ago</span>
  <div class="m-h3">{b['service']}</div>
  <p class="m-small"><strong>Included:</strong> {b.get('included_note', 'n/a')}</p>
  <p class="m-small"><strong>Excluded / Extra:</strong> {b.get('excluded_note', 'n/a')}</p>
  <p class="m-small"><strong>Pro Note:</strong> {b.get('pro_note', 'None')}</p>
</div>
""",
            unsafe_allow_html=True,
        )

    with st.expander("➕ Log a Past Booking", expanded=False):
        with st.form("m_add_booking"):
            b_cat = st.selectbox("UC Core Bucket", list(CORE_CATEGORIES.keys()))
            b_svc = st.text_input("Service Name", placeholder="e.g., Bathroom & Kitchen Cleaning")
            b_days = st.number_input("Days ago", 1, 365, 30)
            b_inc = st.text_input("Included", placeholder="e.g., Tiles, exterior cabinets")
            b_exc = st.text_input("Excluded / Extra", placeholder="e.g., Cabinet interiors")
            b_pro = st.text_input("Preferred Pro Note", placeholder="e.g., Great work; check availability next time")
            if st.form_submit_button("Save Booking", type="primary", use_container_width=True):
                if b_svc.strip():
                    hs["past_bookings"].insert(
                        0,
                        {
                            "category": b_cat,
                            "service": b_svc.strip(),
                            "days_ago": int(b_days),
                            "included_note": b_inc.strip() or "Standard scope",
                            "excluded_note": b_exc.strip() or "None noted",
                            "pro_note": b_pro.strip() or "None",
                        },
                    )
                    st.rerun()

    st.markdown('<div class="uc-sec-hdr"><span class="uc-sec-title">Pending small-chores list</span></div>', unsafe_allow_html=True)
    st.caption("Log small home chores here. Ask HomePulse AI anytime to discover compatible same-pro tasks or decide whether to book now.")
    if not hs["pending_chores"]:
        st.info("No pending chores saved.")
    else:
        for idx, ch in enumerate(hs["pending_chores"]):
            rc1, rc2 = st.columns([4, 1.3])
            rc1.markdown(f"- {ch}")
            if rc2.button("Drop", key=f"m_del_{idx}", use_container_width=True):
                hs["pending_chores"].pop(idx)
                st.rerun()

    new_ch = st.text_input("Add small chore", placeholder="e.g., Loose switch, dripping tap...")
    if st.button("➕ Add Chore", use_container_width=True):
        if new_ch.strip():
            hs["pending_chores"].append(new_ch.strip())
            st.rerun()

    if hs["pending_chores"]:
        if st.button("✨ Ask HomePulse: Ready to Club Now?", type="primary", use_container_width=True):
            go_to_ai_with_prompt(
                f"Here is my Pending Small-Chores list: {', '.join(hs['pending_chores'])}. Help me check if there are compatible same-professional tasks to club into one visit, or if I should go ahead and book this directly."
            )
            st.rerun()

    st.divider()
    package_memory_ui.render_my_packages_section(hs, go_to_ai_with_prompt, list(CORE_CATEGORIES.keys()))


# =====================================================================
# AUTHENTIC URBAN COMPANY MOBILE BOTTOM NAVIGATION DOCK
# =====================================================================
st.markdown('<div class="uc-dock-wrap"></div>', unsafe_allow_html=True)
dock_items = [
    ("UC Home", "🏠\nUC"),
    ("Post-Booking Check-In", "⭐\nCheck-In"),
    ("HomePulse AI", "✨\nHomePulse"),
    ("My Home Memory", "📋\nMemory"),
]
d_cols = st.columns(4)
for idx, (scr_key, scr_lbl) in enumerate(dock_items):
    is_act = st.session_state["active_screen"] == scr_key
    if d_cols[idx].button(
        scr_lbl,
        use_container_width=True,
        type="primary" if is_act else "secondary",
        key=f"dock_{scr_key}",
    ):
        st.session_state["active_screen"] = scr_key
        st.rerun()

st.markdown(
    '<div class="mentor-hint">Independent PM prototype &middot; No UC account, booking, or scraping &middot; Zero discounts. Open left sidebar (&gt;) for personas &amp; Part 7 Telemetry.</div>',
    unsafe_allow_html=True,
)
