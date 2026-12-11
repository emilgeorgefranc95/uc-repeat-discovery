"""UC HomePulse AI — Customer-Side Home Context & Cross-Category Concierge (Part 5 MVP).

Independent PM product-discovery prototype (no affiliation with Urban Company).
- 100% customer-side: zero discounts/coupons, zero partner ops, zero UC scraping/account actions.
- Zero personal identifiers; color-blind-safe indigo/teal/amber/slate palette.
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from typing import Any

import streamlit as st

# Ensure local imports work both locally and on Streamlit Cloud
APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from agent_engine import (  # noqa: E402
    CORE_CATEGORIES,
    DEMO_PERSONAS,
    get_api_key,
    get_contextual_service_tip,
    run_homepulse_agent,
)

st.set_page_config(
    page_title="UC HomePulse AI — Home Service Helper",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Clean Urban-Company-inspired consumer styling (color-blind safe: Obsidian, Indigo, Teal, Amber)
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"] { font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif; }
.block-container { padding-top: 2.6rem; padding-bottom: 2.5rem; max-width: 1120px; }
div.stButton > button p { white-space: normal !important; line-height: 1.25 !important; text-align: center; }
.trace-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.65rem; margin-bottom: 0.6rem; }
.trace-box { background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 10px; padding: 0.55rem 0.75rem; }
.trace-lbl { font-size: 0.72rem; color: #64748B; font-weight: 600; text-transform: uppercase; letter-spacing: 0.03em; }
.trace-val { font-size: 0.88rem; color: #0F172A; font-weight: 700; margin-top: 0.15rem; word-break: break-word; }

.uc-topbar {
    background: linear-gradient(135deg, #0F172A 0%, #1E293B 100%);
    color: #FFFFFF;
    padding: 1.15rem 1.4rem;
    border-radius: 16px;
    margin-bottom: 1rem;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.75rem;
}
.uc-brand { font-size: 1.25rem; font-weight: 800; letter-spacing: -0.02em; }
.uc-sub { font-size: 0.84rem; color: #CBD5E1; margin-top: 0.15rem; }
.uc-pill {
    background: rgba(99, 102, 241, 0.22);
    border: 1px solid rgba(129, 140, 248, 0.55);
    color: #E0E7FF;
    padding: 0.32rem 0.75rem;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
}

.hp-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 14px;
    padding: 1.05rem 1.2rem;
    margin-bottom: 0.85rem;
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
}
.hp-card-indigo {
    background: #F8FAFF;
    border: 1px solid #C7D2FE;
    border-left: 4px solid #4F46E5;
    border-radius: 14px;
    padding: 1.05rem 1.2rem;
    margin-bottom: 0.85rem;
}
.hp-card-teal {
    background: #F0FDFA;
    border: 1px solid #99F6E4;
    border-left: 4px solid #0D9488;
    border-radius: 14px;
    padding: 1.05rem 1.2rem;
    margin-bottom: 0.85rem;
}
.hp-card-amber {
    background: #FFFBEB;
    border: 1px solid #FDE68A;
    border-left: 4px solid #D97706;
    border-radius: 14px;
    padding: 1.05rem 1.2rem;
    margin-bottom: 0.85rem;
}

.hp-badge {
    display: inline-block;
    padding: 0.2rem 0.65rem;
    border-radius: 999px;
    font-size: 0.74rem;
    font-weight: 700;
    letter-spacing: 0.01em;
    margin-bottom: 0.45rem;
}
.badge-indigo { background: #E0E7FF; color: #3730A3; }
.badge-teal   { background: #CCFBF1; color: #115E59; }
.badge-amber  { background: #FEF3C7; color: #92400E; }
.badge-slate  { background: #E2E8F0; color: #334155; }

.hp-muted { color: #475569; font-size: 0.88rem; }
.hp-small { color: #64748B; font-size: 0.80rem; }
.hp-h3 { font-size: 1.05rem; font-weight: 700; color: #0F172A; margin: 0 0 0.35rem 0; }
.hp-quote-strip {
    background: #F1F5F9;
    border-radius: 10px;
    padding: 0.65rem 0.9rem;
    font-size: 0.84rem;
    color: #334155;
    margin-top: 0.5rem;
}
</style>
""",
    unsafe_allow_html=True,
)


def init_state(persona_key: str = "Persona A: Lapsed Cleaning (2BHK · 110d ago)") -> None:
    base = copy.deepcopy(DEMO_PERSONAS[persona_key])
    st.session_state["persona_key"] = persona_key
    st.session_state["home_state"] = base
    st.session_state["active_screen"] = "UC Home"
    st.session_state["selected_category"] = "Home Cleaning"
    st.session_state["checkin_consent"] = None  # None | "yes" | "no"
    st.session_state["checkin_saved"] = False
    st.session_state["prefill_prompt"] = ""
    st.session_state["last_result"] = None
    st.session_state["telemetry"] = {
        "total_runs": 0,
        "tools": {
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


def render_agent_result(res: dict[str, Any]) -> None:
    tool = res.get("tool", "")
    args = res.get("args") or {}
    model_used = res.get("model_used", "unknown")
    latency_ms = res.get("latency_ms", 0)

    if tool == "advise_no_booking_needed":
        vtype = args.get("verdict_type", "SKIP_NOT_NEEDED")
        badge_map = {
            "SKIP_NOT_NEEDED": "Honest Restraint · No Booking Needed",
            "TRY_DIY_FIRST": "Try Quick DIY Check First · Don't Pay Yet",
            "SAVE_TO_CLUB_LATER": "Hold Off · Save to Club With Other Chores",
        }
        st.markdown(
            f"""
<div class="hp-card-teal">
  <span class="hp-badge badge-teal">{badge_map.get(vtype, 'Honest Skip — No Booking Needed')}</span>
  <div class="hp-h3">{args.get('headline', 'No booking needed right now')}</div>
  <p style="margin:0.3rem 0 0.55rem 0; color:#1E293B;">{args.get('plain_explanation', '')}</p>
  <div class="hp-quote-strip"><strong>Recommended Next Step:</strong> {args.get('diy_or_next_step', '')}</div>
</div>
""",
            unsafe_allow_html=True,
        )
        chore = (args.get("suggested_chore_to_save") or "").strip()
        if chore:
            if st.button(f"➕ Save '{chore}' to My Pending Chores List", key=f"save_chore_{chore[:20]}_{st.session_state['telemetry']['total_runs']}"):
                if chore not in st.session_state["home_state"]["pending_chores"]:
                    st.session_state["home_state"]["pending_chores"].append(chore)
                    st.success(f"Saved '{chore}' to your Pending Chores list. We'll help you club it once 2–3 small tasks add up!")
                else:
                    st.info("Already in your Pending Chores list.")

    elif tool == "plan_smart_clubbing":
        st.markdown(
            f"""
<div class="hp-card-indigo">
  <span class="hp-badge badge-indigo">Smart Cross-Category Clubbing Plan · Zero Discounts</span>
  <div class="hp-h3">{args.get('headline', 'Relevant Services Worth Clubbing')}</div>
</div>
""",
            unsafe_allow_html=True,
        )
        items = args.get("recommended_club_items") or []
        cols = st.columns(max(1, min(2, len(items))))
        for idx, item in enumerate(items[:2]):
            with cols[idx]:
                st.markdown(
                    f"""
<div class="hp-card">
  <span class="hp-badge badge-slate">{item.get('category', 'Core Service')}</span>
  <div class="hp-h3">{item.get('service_name', '')}</div>
  <p style="font-size:0.9rem; color:#1E293B; margin-bottom:0.5rem;"><strong>Why this fits your home:</strong> {item.get('why_it_fits_your_home', '')}</p>
  <p class="hp-small" style="margin:0.2rem 0;"><strong>Usually included:</strong> {item.get('usually_included', '')}</p>
  <p class="hp-small" style="margin:0.2rem 0;"><strong>Usually extra (verify upfront):</strong> {item.get('usually_extra', '')}</p>
</div>
""",
                    unsafe_allow_html=True,
                )
        st.markdown(
            f"""
<div class="hp-card-teal">
  <p style="margin:0 0 0.35rem 0; font-size:0.88rem;"><strong>Intentionally Skipped (Zero Over-Nudging):</strong> {args.get('intentionally_skipped', '')}</p>
  <p style="margin:0; font-size:0.88rem;"><strong>Before the Pro Arrives:</strong> {args.get('before_pro_arrives_tip', '')}</p>
</div>
""",
            unsafe_allow_html=True,
        )

    elif tool == "recommend_cross_category_next":
        st.markdown(
            f"""
<div class="hp-card-indigo">
  <span class="hp-badge badge-indigo">History-Aware Next Service Suggestions</span>
  <div class="hp-h3">{args.get('headline', 'Relevant Gaps for Your Home')}</div>
</div>
""",
            unsafe_allow_html=True,
        )
        recs = args.get("recommendations") or []
        cols = st.columns(max(1, min(2, len(recs))))
        for idx, item in enumerate(recs[:2]):
            with cols[idx]:
                st.markdown(
                    f"""
<div class="hp-card">
  <span class="hp-badge badge-slate">{item.get('category', 'Core Service')}</span>
  <div class="hp-h3">{item.get('service_name', '')}</div>
  <p style="font-size:0.9rem; color:#1E293B; margin-bottom:0.5rem;"><strong>Why now for your home:</strong> {item.get('why_now', '')}</p>
  <p class="hp-small" style="margin:0.2rem 0;"><strong>Usually included:</strong> {item.get('usually_included', '')}</p>
  <p class="hp-small" style="margin:0.2rem 0;"><strong>Usually extra (verify upfront):</strong> {item.get('usually_extra', '')}</p>
</div>
""",
                    unsafe_allow_html=True,
                )
        st.markdown(
            f"""
<div class="hp-card-teal">
  <p style="margin:0; font-size:0.88rem;"><strong>Intentionally Skipped (No Spam):</strong> {args.get('intentionally_skipped', '')}</p>
</div>
""",
            unsafe_allow_html=True,
        )

    elif tool == "identify_issue_from_photo":
        verdict = args.get("book_club_or_skip", "BOOK_STANDALONE")
        v_map = {
            "BOOK_STANDALONE": ("Photo Match · Worth Booking Directly", "badge-indigo", "hp-card-indigo"),
            "CLUB_WITH_OTHER_TASKS": ("Photo Match · Best Clubbed With Other Chores", "badge-amber", "hp-card-amber"),
            "TRY_DIY_OR_SKIP": ("Photo Check · Try Quick DIY First / Skip Booking", "badge-teal", "hp-card-teal"),
        }
        b_label, b_cls, c_cls = v_map.get(verdict, ("Photo Match Found", "badge-indigo", "hp-card-indigo"))
        st.markdown(
            f"""
<div class="{c_cls}">
  <span class="hp-badge {b_cls}">{b_label}</span>
  <div class="hp-h3">{args.get('headline', 'Home Issue Identified')}</div>
  <p style="margin:0.3rem 0; color:#1E293B;"><strong>What the photo shows:</strong> {args.get('what_photo_shows', '')}</p>
  <p style="margin:0.3rem 0; color:#0F172A;"><strong>Matched UC Core Category:</strong> {args.get('matched_uc_category', '')} &rarr; <strong>{args.get('matched_service', '')}</strong></p>
</div>
""",
            unsafe_allow_html=True,
        )
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(
                f"""
<div class="hp-card">
  <div class="hp-h3">1. Safe Quick Check Before Paying</div>
  <p style="font-size:0.88rem; color:#1E293B; margin:0;">{args.get('safe_quick_check_first', '')}</p>
</div>
""",
                unsafe_allow_html=True,
            )
        with c2:
            st.markdown(
                f"""
<div class="hp-card">
  <div class="hp-h3">2. Smart Clubbing Idea</div>
  <p style="font-size:0.88rem; color:#1E293B; margin:0;">{args.get('smart_clubbing_idea', '')}</p>
</div>
""",
                unsafe_allow_html=True,
            )
        st.markdown(
            f"""
<div class="hp-card">
  <p class="hp-small" style="margin:0.15rem 0;"><strong>Usually included:</strong> {args.get('usually_included', '')}</p>
  <p class="hp-small" style="margin:0.15rem 0;"><strong>Usually extra (confirm upfront before approving quote):</strong> {args.get('usually_extra_to_confirm', '')}</p>
</div>
""",
            unsafe_allow_html=True,
        )
        if verdict in ("CLUB_WITH_OTHER_TASKS", "TRY_DIY_OR_SKIP"):
            svc = (args.get("matched_service") or "Photo home issue").strip()
            if st.button(f"➕ Save '{svc}' to Pending Chores List", key=f"save_photo_{st.session_state['telemetry']['total_runs']}"):
                if svc not in st.session_state["home_state"]["pending_chores"]:
                    st.session_state["home_state"]["pending_chores"].append(svc)
                    st.success(f"Saved '{svc}' to your Pending Chores list.")

    # Part 7 Transparent Agent Decision Trace for Mentors
    with st.expander("🔍 Agent Decision Trace (Part 7 Tool-Selection & Non-Nudge Audit)", expanded=False):
        signals = args.get("context_signals_used") or []
        non_nudge_fired = tool == "advise_no_booking_needed" or args.get("book_club_or_skip") == "TRY_DIY_OR_SKIP"
        restraint_str = "YES (Skip / Wait)" if non_nudge_fired else "No (Real Need)"
        st.markdown(
            f"""
<div class="trace-grid">
  <div class="trace-box"><div class="trace-lbl">Tool Chosen</div><div class="trace-val">{tool}</div></div>
  <div class="trace-box"><div class="trace-lbl">Non-Nudge Restraint</div><div class="trace-val">{restraint_str}</div></div>
  <div class="trace-box"><div class="trace-lbl">Model &amp; Latency</div><div class="trace-val">{model_used} &middot; {latency_ms}ms</div></div>
</div>
""",
            unsafe_allow_html=True,
        )
        st.caption("**Home Context Signals Read:** " + (", ".join(signals) if signals else "Home profile & past booking history"))
        st.caption("**Guardrail Check:** Zero discounts/coupons · Zero InstaHelp · Zero UC account actions or scraping.")


# =====================================================================
# SIDEBAR — Demo Persona Switcher, Live Home Summary & Part 7 Telemetry
# =====================================================================
with st.sidebar:
    st.markdown("### 🏠 HomePulse AI Setup")
    st.caption("Pick an interview-based persona or build your own home to test live.")

    persona_names = list(DEMO_PERSONAS.keys())
    chosen = st.selectbox(
        "Test Household Profile",
        persona_names,
        index=persona_names.index(st.session_state["persona_key"]),
    )
    if chosen != st.session_state["persona_key"]:
        init_state(chosen)
        st.rerun()

    hs = st.session_state["home_state"]
    st.divider()
    st.markdown("**Current Home Context**")
    status_lbl = "✅ Home Profile Active" if hs.get("profile_completed") else "⚪ Not Completed Yet"
    st.caption(status_lbl)
    st.markdown(
        f"- **Setup:** {hs['home_type']} ({hs['city']})\n"
        f"- **Daily Maid:** {hs['daily_maid']}\n"
        f"- **Season/Trigger:** {hs['season']}\n"
        f"- **Appliances ({len(hs['appliances'])}):** {', '.join(hs['appliances'][:4]) or 'None'}"
        + ("..." if len(hs["appliances"]) > 4 else "")
        + f"\n- **Past Bookings Logged:** {len(hs['past_bookings'])}\n"
        + f"- **Pending Small Chores:** {len(hs['pending_chores'])}"
    )
    if hs.get("home_custom_note"):
        st.caption(f"📝 Custom note: *{hs['home_custom_note']}*")

    st.divider()
    st.markdown("**Part 7 Live Guardrail Telemetry**")
    tel = st.session_state["telemetry"]
    runs = tel["total_runs"]
    restraint_pct = f"{(tel['restraint_count'] / runs * 100):.0f}%" if runs else "0%"
    m1, m2 = st.columns(2)
    m1.metric("AI Queries", runs)
    m2.metric("Restraint %", restraint_pct, help="% of responses where AI honestly advised skipping/waiting instead of nudging a booking")
    if runs > 0:
        st.caption(
            f"Tools routed: Skip/Wait (`{tel['tools']['advise_no_booking_needed']}`) · "
            f"Club (`{tel['tools']['plan_smart_clubbing']}`) · "
            f"Next (`{tel['tools']['recommend_cross_category_next']}`) · "
            f"Photo (`{tel['tools']['identify_issue_from_photo']}`)"
        )

    st.divider()
    st.caption(
        "**Scope Compliance:** Independent PM prototype. Uses only user-entered home details + public home-care knowledge. "
        "Does not scrape UC, book services, or offer discounts."
    )


# =====================================================================
# TOP BAR & 4-SCREEN NAVIGATION
# =====================================================================
hs = st.session_state["home_state"]
st.markdown(
    f"""
<div class="uc-topbar">
  <div>
    <div class="uc-brand">Urban Company · HomePulse AI</div>
    <div class="uc-sub">{hs['city']} &bull; {hs['home_type']} &bull; Pull-Based Home Context & Cross-Category Helper (Zero Spam)</div>
  </div>
  <div class="uc-pill">100% Customer-Side Prototype &bull; Zero Discounts</div>
</div>
""",
    unsafe_allow_html=True,
)

nav_screens = ["UC Home", "Post-Booking Check-In", "HomePulse AI", "My Home Memory"]
nav_cols = st.columns(4)
nav_icons = {
    "UC Home": "🏠 1. UC Home",
    "Post-Booking Check-In": "⭐ 2. Check-In",
    "HomePulse AI": "✨ 3. HomePulse AI",
    "My Home Memory": "📋 4. Home Memory",
}
for idx, scr in enumerate(nav_screens):
    is_active = st.session_state["active_screen"] == scr
    if nav_cols[idx].button(
        nav_icons[scr],
        use_container_width=True,
        type="primary" if is_active else "secondary",
        key=f"nav_{scr}",
    ):
        st.session_state["active_screen"] = scr
        st.rerun()

st.markdown("")
active = st.session_state["active_screen"]


# =====================================================================
# SCREEN 1: UC HOME SCREEN (Quiet HomePulse Button + Contextual Service Preview)
# =====================================================================
if active == "UC Home":
    top_left, top_right = st.columns([3, 1.35])
    with top_left:
        st.markdown("### Home Services Near You")
        st.caption("Tap any core category below to see tailored scope & cross-category advice for your home (InstaHelp excluded per brief).")
    with top_right:
        st.markdown("")
        if st.button("✨ HomePulse AI", type="primary", use_container_width=True, help="Voluntary pull-based helper — never pops up uninvited!"):
            st.session_state["active_screen"] = "HomePulse AI"
            st.rerun()

    if not hs.get("profile_completed"):
        st.info(
            "Your Home Profile isn't set up yet — Urban Company currently only knows your phone & name. "
            "Try **Screen 2 (Post-Booking Check-In)** to voluntarily share 3 quick home details!"
        )

    # 6 Core Category Tiles (3x2 grid)
    cat_list = list(CORE_CATEGORIES.keys())
    for row_start in (0, 3):
        cols = st.columns(3)
        for i in range(3):
            cat = cat_list[row_start + i]
            info = CORE_CATEGORIES[cat]
            is_sel = st.session_state["selected_category"] == cat
            with cols[i]:
                if st.button(
                    f"{info['icon']}  {cat}\n\n{info['short']}",
                    use_container_width=True,
                    type="primary" if is_sel else "secondary",
                    key=f"cat_tile_{cat}",
                ):
                    st.session_state["selected_category"] = cat
                    st.rerun()

    # Contextual Service Preview Card (#5 — Hover/Select specialization!)
    sel_cat = st.session_state["selected_category"]
    tip = get_contextual_service_tip(sel_cat, hs)
    cat_info = CORE_CATEGORIES[sel_cat]

    tone_class = {"skip": "hp-card-teal", "club": "hp-card-indigo", "photo": "hp-card-amber"}.get(tip["badge_tone"], "hp-card")
    badge_cls = {"skip": "badge-teal", "club": "badge-indigo", "photo": "badge-amber"}.get(tip["badge_tone"], "badge-slate")

    st.markdown(
        f"""
<div class="{tone_class}">
  <span class="hp-badge {badge_cls}">HomePulse Preview for {sel_cat} &bull; {tip['badge']}</span>
  <div class="hp-h3">Tailored for Your {hs['home_type']} ({hs['daily_maid']})</div>
  <p style="margin:0.3rem 0 0.5rem 0; color:#1E293B;">{tip['message']}</p>
  <p class="hp-small" style="margin:0;"><strong>Scope & Planning Note:</strong> {tip['club_idea']}</p>
</div>
""",
        unsafe_allow_html=True,
    )

    sc1, sc2 = st.columns(2)
    with sc1:
        with st.expander(f"What's usually INCLUDED in {sel_cat}", expanded=False):
            for x in cat_info["usually_included"]:
                st.markdown(f"- {x}")
    with sc2:
        with st.expander(f"What's usually EXTRA / Excluded in {sel_cat}", expanded=False):
            for x in cat_info["usually_extra"]:
                st.markdown(f"- {x}")

    act1, act2, act3 = st.columns([1.6, 1.4, 1.4])
    with act1:
        if st.button(f"✨ Ask HomePulse AI About {sel_cat}", type="primary", use_container_width=True):
            go_to_ai_with_prompt(tip["suggested_prompt"])
            st.rerun()
    with act2:
        if st.button("📷 Snap a Photo of an Issue Instead", use_container_width=True):
            st.session_state["active_screen"] = "HomePulse AI"
            st.rerun()
    with act3:
        if st.button("⭐ Simulate Post-Booking Check-In", use_container_width=True):
            st.session_state["active_screen"] = "Post-Booking Check-In"
            st.rerun()


# =====================================================================
# SCREEN 2: POST-BOOKING FEEDBACK + VOLUNTARY 3-QUESTION HOME PROFILE (#2, #3, #4)
# =====================================================================
elif active == "Post-Booking Check-In":
    st.markdown("### Post-Booking Experience: Right After Home Cleaning Completes")
    st.caption(
        "Today, Urban Company only asks for Mobile, Location, Name, Email, DOB, and Anniversary. "
        "Here is how UC can voluntarily collect lightweight **home-focused** context right after a booking rating, with zero push spam."
    )

    # Step 1: Rating Card
    st.markdown(
        """
<div class="hp-card">
  <span class="hp-badge badge-teal">Booking Completed &bull; Home Cleaning</span>
  <div class="hp-h3">How did your Full Home Deep Cleaning go today?</div>
</div>
""",
        unsafe_allow_html=True,
    )
    rating = st.slider("Your Rating", min_value=1, max_value=5, value=5, format="%d ★")
    st.caption(f"Rated **{rating} ★** — Smooth booking completed.")

    st.markdown("")
    # Step 2: Voluntary Consent Gate (#2)
    st.markdown(
        """
<div class="hp-card-indigo">
  <span class="hp-badge badge-indigo">Voluntary Opt-In &bull; Zero Privacy Creep</span>
  <div class="hp-h3">Are you willing to share 3 quick details about your home so we stop showing irrelevant offers?</div>
  <p class="hp-muted" style="margin:0;">We only ask about your home setup and appliances (never invasive personal questions). You stay in full control.</p>
</div>
""",
        unsafe_allow_html=True,
    )

    c_yes, c_no = st.columns(2)
    with c_yes:
        if st.button("✅ Yes, takes 15 seconds", type="primary", use_container_width=True):
            st.session_state["checkin_consent"] = "yes"
            st.session_state["checkin_saved"] = False
            st.rerun()
    with c_no:
        if st.button("🔕 No thanks, leave me alone", use_container_width=True):
            st.session_state["checkin_consent"] = "no"
            st.session_state["checkin_saved"] = False
            st.rerun()

    if st.session_state["checkin_consent"] == "no":
        st.markdown(
            """
<div class="hp-card-teal">
  <div class="hp-h3">Got it! Zero follow-up nudges.</div>
  <p class="hp-muted" style="margin:0;">We've respected your preference — no pop-ups and no promotional notifications. You can open HomePulse AI anytime from the home screen if you ever want advice.</p>
</div>
""",
            unsafe_allow_html=True,
        )

    elif st.session_state["checkin_consent"] == "yes":
        st.markdown("#### Quick 3-Question Home Check-In *(Every question has an 'Other / Custom' input!)*")
        with st.form("home_profile_form"):
            # Question 1: Home Setup & Daily Maid + Custom Other
            st.markdown("**1. What best describes your home & daily cleaning help?**")
            q1a, q1b = st.columns(2)
            home_opts = ["1BHK / Studio Flat", "2-3BHK Apartment", "Independent House / Villa", "Shared Flat / Flatmates"]
            cur_ht = hs["home_type"] if hs["home_type"] in home_opts else "2-3BHK Apartment"
            new_home_type = q1a.selectbox("Home Size / Type", home_opts, index=home_opts.index(cur_ht))

            maid_opts = ["Yes (daily sweeping, mopping, dishes)", "Part-time / Weekly maid", "No daily maid"]
            cur_m = hs["daily_maid"] if hs["daily_maid"] in maid_opts else maid_opts[0]
            new_maid = q1b.selectbox("Regular Househelp / Maid?", maid_opts, index=maid_opts.index(cur_m))
            new_home_custom = st.text_input(
                "Other / Custom home detail (optional)",
                value=hs.get("home_custom_note", ""),
                placeholder="e.g., Living with elderly parents, 2 balconies, pet dog, rented flat...",
            )

            st.divider()
            # Question 2: Appliances & Key Surfaces + Custom Other
            st.markdown("**2. Which major appliances or surfaces do you maintain at home?**")
            app_opts = [
                "AC",
                "RO Purifier",
                "Kitchen Chimney",
                "Geyser",
                "Washing Machine",
                "Sofa / Upholstery",
                "Modular Kitchen Cabinets",
                "Ceiling Fans & Lights",
                "Painted Interior Walls",
            ]
            default_apps = [a for a in hs.get("appliances", []) if a in app_opts]
            new_apps = st.multiselect("Select all that apply", app_opts, default=default_apps)
            new_app_custom = st.text_input(
                "Other / Custom appliance or trouble spot (optional)",
                value=hs.get("appliance_custom_note", ""),
                placeholder="e.g., Balcony dampness patch, dishwasher, wood polish, glass shower partition...",
            )

            st.divider()
            # Question 3: Season/Context & Update Preference + Custom Other
            st.markdown("**3. How should HomePulse stay helpful after your booking?**")
            q3a, q3b = st.columns(2)
            pref_opts = [
                "Quiet in-app only (zero push notifications)",
                "Only major seasonal check-ins (2x/year, zero coupons)",
                "Help me track past service scope & preferred pro",
            ]
            cur_p = hs["update_pref"] if hs["update_pref"] in pref_opts else pref_opts[0]
            new_pref = q3a.selectbox("Communication Preference", pref_opts, index=pref_opts.index(cur_p))

            season_opts = ["Regular Week", "Pre-Festival / Guests Coming", "Pre-Summer Heat", "Monsoon / Humidity", "Moving Into / Out of Flat"]
            cur_s = hs["season"] if hs["season"] in season_opts else season_opts[0]
            new_season = q3b.selectbox("Current Home Context / Season", season_opts, index=season_opts.index(cur_s))

            new_pref_custom = st.text_input(
                "Other / Custom preference (optional)",
                value=hs.get("update_custom_note", ""),
                placeholder="e.g., Only suggest services I can club together; never send sales calls...",
            )

            submitted = st.form_submit_button("💾 Save My Home Profile to HomePulse AI", type="primary", use_container_width=True)
            if submitted:
                hs["profile_completed"] = True
                hs["home_type"] = new_home_type
                hs["daily_maid"] = new_maid
                hs["home_custom_note"] = new_home_custom.strip()
                hs["appliances"] = new_apps
                hs["appliance_custom_note"] = new_app_custom.strip()
                hs["update_pref"] = new_pref
                hs["season"] = new_season
                hs["update_custom_note"] = new_pref_custom.strip()
                st.session_state["checkin_saved"] = True
                st.rerun()

        if st.session_state.get("checkin_saved"):
            st.success("Home Profile updated! HomePulse AI will now tailor every recommendation and skip what your home doesn't need.")
            if st.button("✨ See My Personalized Recommendations in HomePulse AI", type="primary"):
                go_to_ai_with_prompt(
                    "I just completed my Home Profile after Home Cleaning. Based on my home setup, appliances, custom notes, and past bookings, what 1–2 cross-category services actually make sense next — and what should I skip?"
                )
                st.rerun()


# =====================================================================
# SCREEN 3: HOMEPULSE AI HELPER (Text Reasoning + Photo Upload Vision!)
# =====================================================================
elif active == "HomePulse AI":
    st.markdown("### ✨ HomePulse AI — Your Honest Home Service Helper")
    st.caption(
        "Pull-based, zero-spam AI helper. Ask in plain English OR snap a photo of any home issue. "
        "The AI reads your Home Profile + Past Bookings and chooses the right tool — including honestly telling you when **NOT** to book."
    )

    api_key = get_api_key(st.secrets if hasattr(st, "secrets") else None)

    tab_text, tab_photo = st.tabs(["💬 Ask or Plan a Service (Text)", "📷 Snap & Match a Home Issue (Photo)"])

    with tab_text:
        st.markdown("**Quick Test Scenarios (Click any or write your own below):**")
        s_cols = st.columns(2)
        quick_prompts = [
            ("🎉 Club with Living Room Cleaning (Guests)", "I'm booking living room deep cleaning next week before guests arrive. What other related cross-category services make sense to club with it, and what should I skip?"),
            ("🚰 Single Dripping Tap — Worth Booking?", "Just one kitchen tap is dripping slowly. Should I book Urban Company right now just for this?"),
            ("🛡️ Cleaned Recently — Do I Need Anything?", "I already did full home cleaning 30 days ago and I have a daily maid. Do I really need to book any cleaning service right now?"),
            ("📋 2nd Visit Scope Check (Inclusions vs Extra)", "My 2nd full home deep cleaning visit is coming up. Based on my past booking notes, what is usually included vs charged extra (like cabinet interiors) before the pro arrives?"),
        ]
        for idx, (lbl, ptxt) in enumerate(quick_prompts):
            if s_cols[idx % 2].button(lbl, use_container_width=True, key=f"qp_{idx}"):
                st.session_state["prefill_prompt"] = ptxt
                st.rerun()

        user_q = st.text_area(
            "What's going on at home right now?",
            value=st.session_state.get("prefill_prompt", ""),
            height=90,
            placeholder="e.g., Guests are coming next weekend, my chimney feels greasy, and one bathroom switch is loose. What makes sense to book or club?",
        )

        if st.button("✨ Get Honest AI Guidance", type="primary", use_container_width=True, key="run_text_ai"):
            if not user_q.strip():
                st.warning("Type a quick question or pick one of the test scenarios above.")
            else:
                with st.spinner("HomePulse AI is checking your Home Profile, booking history, and choosing the right tool..."):
                    res = run_homepulse_agent(user_q.strip(), hs, api_key)
                record_telemetry(res)
                st.session_state["last_result"] = res
                st.rerun()

    with tab_photo:
        st.markdown(
            """
<div class="hp-card-amber">
  <span class="hp-badge badge-amber">Photo-to-Service Matching (Gemini Vision)</span>
  <div class="hp-h3">Not sure which Urban Company service handles a home issue? Snap a photo!</div>
  <p class="hp-muted" style="margin:0;">Example: peeling wall paint or putty, balcony dampness, leaky sink pipe, greasy kitchen chimney, dusty AC unit, or cracked tile. The AI identifies the exact core category, checks safe DIY steps first, and tells you whether to book, club, or skip.</p>
</div>
""",
            unsafe_allow_html=True,
        )
        uploaded_img = st.file_uploader("Upload a photo of the home issue (JPG / PNG)", type=["jpg", "jpeg", "png"])
        photo_note = st.text_input(
            "Add 1 short line of context (optional)",
            placeholder="e.g., Wall putty is peeling near our balcony door after rain — which service do I even book?",
        )
        if uploaded_img is not None:
            st.image(uploaded_img, caption="Uploaded home issue photo", width=360)
            if st.button("🔍 Inspect Photo & Match Service", type="primary", use_container_width=True, key="run_photo_ai"):
                img_bytes = uploaded_img.getvalue()
                mime = uploaded_img.type or "image/jpeg"
                q_text = photo_note.strip() or "Please inspect this photo of my home issue, tell me what it looks like, which exact Urban Company core category handles it, any safe quick check first, what is usually included vs extra, and whether to book standalone, club, or skip."
                with st.spinner("Inspecting photo with Gemini Vision and checking your Home Profile..."):
                    res = run_homepulse_agent(q_text, hs, api_key, image_bytes=img_bytes, image_mime=mime)
                record_telemetry(res)
                st.session_state["last_result"] = res
                st.rerun()

    # Render latest AI response cleanly
    if st.session_state.get("last_result"):
        st.divider()
        render_agent_result(st.session_state["last_result"])


# =====================================================================
# SCREEN 4: MY HOME MEMORY (Past Service Log + Pending Small-Chores Clubbing)
# =====================================================================
elif active == "My Home Memory":
    st.markdown("### 📋 My Home Memory & Pending Small-Chores List")
    st.caption(
        "Customer-owned memory (zero UC account scraping). Keeps track of what was included vs. excluded in past visits, "
        "preferred pro notes, and small tasks waiting to be clubbed together."
    )

    col_hist, col_chores = st.columns([1.35, 1])

    with col_hist:
        st.markdown("#### Past Completed Bookings")
        if not hs["past_bookings"]:
            st.info("No past bookings logged yet. Add one below so HomePulse AI avoids repeating recent services.")
        for idx, b in enumerate(hs["past_bookings"]):
            st.markdown(
                f"""
<div class="hp-card">
  <span class="hp-badge badge-slate">{b['category']} &bull; {b['days_ago']} days ago</span>
  <div class="hp-h3">{b['service']}</div>
  <p class="hp-small" style="margin:0.2rem 0;"><strong>Included:</strong> {b.get('included_note', 'Not recorded')}</p>
  <p class="hp-small" style="margin:0.2rem 0;"><strong>Excluded / Extra:</strong> {b.get('excluded_note', 'Not recorded')}</p>
  <p class="hp-small" style="margin:0.2rem 0;"><strong>Preferred Pro Note:</strong> {b.get('pro_note', 'None')}</p>
</div>
""",
                unsafe_allow_html=True,
            )

        with st.expander("➕ Log Another Past Booking", expanded=False):
            with st.form("add_booking_form"):
                b_cat = st.selectbox("Core Category", list(CORE_CATEGORIES.keys()))
                b_svc = st.text_input("Service Name", placeholder="e.g., AC Foam-Jet Service, Bathroom Deep Clean")
                b_days = st.number_input("How many days ago?", min_value=1, max_value=365, value=30)
                b_inc = st.text_input("What was included?", placeholder="e.g., Floor scrubbing, exterior cabinets")
                b_exc = st.text_input("What was excluded / charged extra?", placeholder="e.g., Inside cabinets, exhaust fan")
                b_pro = st.text_input("Preferred Pro / Visit Note", placeholder="e.g., Ravi did great work; check availability next time")
                if st.form_submit_button("Save to Home Memory", type="primary"):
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
                        st.success("Added to your Home Memory!")
                        st.rerun()

    with col_chores:
        st.markdown("#### Pending Small-Chores List")
        st.caption("Park tiny 1-off fixes here instead of paying standalone platform fees — club them once 2–3 accumulate!")
        if not hs["pending_chores"]:
            st.info("No pending chores saved right now.")
        else:
            for idx, ch in enumerate(hs["pending_chores"]):
                r1, r2 = st.columns([4.2, 1.3])
                r1.markdown(f"- {ch}")
                if r2.button("Drop", key=f"del_chore_{idx}", help="Remove chore", use_container_width=True):
                    hs["pending_chores"].pop(idx)
                    st.rerun()

        new_chore = st.text_input("Add a small pending home chore", placeholder="e.g., Loose balcony switch, noisy exhaust fan")
        if st.button("➕ Add Chore", use_container_width=True):
            if new_chore.strip():
                hs["pending_chores"].append(new_chore.strip())
                st.rerun()

        st.markdown("")
        if hs["pending_chores"]:
            if st.button("✨ Ask HomePulse AI: Ready to Club These Now?", type="primary", use_container_width=True):
                chore_str = ", ".join(hs["pending_chores"])
                go_to_ai_with_prompt(
                    f"Here is my current Pending Small-Chores list: {chore_str}. Are these enough to club into a worthwhile Urban Company booking now, or should I still wait?"
                )
                st.rerun()
