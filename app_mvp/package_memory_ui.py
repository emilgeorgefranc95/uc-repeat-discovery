"""Package Memory UI — Additive 'My Packages' section for My Home Memory.

Designed as a drop-in, non-invasive UI module so the existing My Home Memory screen,
layout, navigation, and styling remain completely untouched.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any, Callable

import streamlit as st

from package_memory import (
    normalize_package,
    record_visit_completed,
    today_ist,
)


def render_my_packages_section(
    hs: dict[str, Any],
    go_to_ai_fn: Callable[[str], None],
    categories: list[str],
) -> None:
    """Render the additive 'My Packages' section inside My Home Memory."""
    st.markdown(
        '<div class="uc-sec-hdr"><span class="uc-sec-title">My Packages</span>'
        '<span class="uc-sec-link">Package Memory</span></div>',
        unsafe_allow_html=True,
    )
    st.caption(
        "Preserves your original multi-visit package inclusions, exclusions, and remaining visits "
        "even if current service catalogue packages change."
    )

    packages: list[dict[str, Any]] = hs.setdefault("packages", [])

    if not packages:
        st.info("No multi-visit packages saved yet. Add one below (or pick 'Sneha – Package Memory Test' in the sidebar).")
    else:
        for idx, raw_pkg in enumerate(packages):
            p = normalize_package(raw_pkg)
            # Keep normalized auto-calculated fields in sync without mutating original terms
            packages[idx] = p

            status = p["package_status"]
            status_cls = {"Active": "pill-teal", "Completed": "pill-slate", "Expired": "pill-amber"}.get(status, "pill-slate")
            sim_badge = '<span class="m-pill pill-amber" style="margin-left:0.35rem;">Simulated Test Data</span>' if p["is_simulated"] else ""

            inc_html = "".join(f"<li>{item}</li>" for item in p["original_inclusions"]) or "<li>Not recorded</li>"
            exc_html = "".join(f"<li>{item}</li>" for item in p["original_exclusions"]) or "<li>None recorded</li>"

            st.markdown(
                f"""
<div class="m-card-violet">
  <div>
    <span class="m-pill {status_cls}">{status}</span>
    <span class="m-pill pill-slate" style="margin-left:0.25rem;">{p['service_category']}</span>
    {sim_badge}
  </div>
  <div class="m-h3">{p['package_name']}</div>
  <p class="m-small"><strong>Purchased:</strong> {p['purchase_date'] or 'Not set'} &bull; <strong>Expires:</strong> {p['expiry_date'] or 'Not set'}</p>
  <p class="m-small" style="color:#0F172A;"><strong>Visits:</strong> {p['total_visits']} purchased &middot; {p['completed_visits']} completed &middot; <strong>{p['remaining_visits']} remaining</strong></p>
</div>
""",
                unsafe_allow_html=True,
            )

            # Visit progress indicator
            progress_val = min(1.0, p["completed_visits"] / max(1, p["total_visits"]))
            st.progress(
                progress_val,
                text=f"Visit progress: {p['completed_visits']} of {p['total_visits']} completed ({p['remaining_visits']} remaining)",
            )

            # Clear visual separation: Original Inclusions vs Original Exclusions (Additional Payment)
            st.markdown(
                f"""
<div class="m-card-teal" style="padding:0.65rem 0.8rem;">
  <span class="m-pill pill-teal">Included in Original Package (Already Covered)</span>
  <ul style="margin:0.25rem 0 0 1.1rem; padding:0; font-size:0.76rem; color:#0F172A;">{inc_html}</ul>
</div>
<div class="m-card-amber" style="padding:0.65rem 0.8rem;">
  <span class="m-pill pill-amber">Original Exclusions (May Require Additional Payment)</span>
  <ul style="margin:0.25rem 0 0 1.1rem; padding:0; font-size:0.76rem; color:#0F172A;">{exc_html}</ul>
  <p class="m-small" style="margin-top:0.35rem;">{p['catalogue_note']}</p>
</div>
""",
                unsafe_allow_html=True,
            )

            # Explicit controls: Ask AI + Explicit visit completion (never auto-marked!)
            b1, b2 = st.columns(2)
            with b1:
                if st.button("✨ Ask AI About Pack", type="primary", use_container_width=True, key=f"pkg_ask_{idx}"):
                    go_to_ai_fn(
                        f"What was included vs excluded in my '{p['package_name']}' package, how many visits do I have left, and is it still valid?"
                    )
                    st.rerun()
            with b2:
                can_complete = p["remaining_visits"] > 0 and p["package_status"] == "Active"
                if st.button(
                    "✅ Record 1 Visit Done",
                    use_container_width=True,
                    disabled=not can_complete,
                    key=f"pkg_done_{idx}",
                    help="Visits are only marked completed when you explicitly record completion.",
                ):
                    packages[idx] = record_visit_completed(p)
                    st.rerun()

    # Optional additive form to save a new multi-visit package
    with st.expander("➕ Add a Multi-Visit Package", expanded=False):
        with st.form("m_add_package_form"):
            p_name = st.text_input("Package Name", placeholder="e.g., Full Home Deep Cleaning (2-Visit Pack)")
            p_cat = st.selectbox("Service Category", categories, key="pkg_cat_sel")
            d1, d2 = st.columns(2)
            today_d = today_ist()
            p_buy = d1.date_input("Purchase Date", value=today_d)
            p_exp = d2.date_input("Expiry Date", value=today_d + timedelta(days=365))
            v1, v2 = st.columns(2)
            p_tot = v1.number_input("Total Visits Purchased", min_value=1, max_value=24, value=2)
            p_done = v2.number_input("Completed Visits", min_value=0, max_value=24, value=0)
            p_inc = st.text_area(
                "Original Inclusions (one per line)",
                height=70,
                placeholder="Floor scrubbing\nExterior kitchen cabinets\nBathroom descaling",
            )
            p_exc = st.text_area(
                "Original Exclusions / Additional Payment Items (one per line)",
                height=70,
                placeholder="Interior kitchen cabinets\nChimney dismantling",
            )
            if st.form_submit_button("Save Package to Memory", type="primary", use_container_width=True):
                if not p_name.strip():
                    st.warning("Please enter a Package Name.")
                else:
                    new_pkg = normalize_package(
                        {
                            "package_name": p_name.strip(),
                            "service_category": p_cat,
                            "purchase_date": p_buy.isoformat(),
                            "total_visits": int(p_tot),
                            "completed_visits": min(int(p_done), int(p_tot)),
                            "expiry_date": p_exp.isoformat(),
                            "original_inclusions": [line.strip() for line in p_inc.splitlines() if line.strip()],
                            "original_exclusions": [line.strip() for line in p_exc.splitlines() if line.strip()],
                            "is_simulated": False,
                        }
                    )
                    packages.insert(0, new_pkg)
                    st.rerun()


def render_package_scope_card(res: dict[str, Any]) -> None:
    """Render a clean, verbatim Included vs Excluded Services card when attached to an AI package response."""
    card = res.get("package_scope_card")
    if not card:
        return
    inc_html = "".join(f"<li>{x}</li>" for x in card.get("included_services", []))
    exc_html = "".join(f"<li>{x}</li>" for x in card.get("excluded_services", []))
    st.markdown(
        f"""
<div class="m-card-teal" style="padding:0.65rem 0.8rem;">
  <span class="m-pill pill-teal">Included Services ({len(card.get('included_services', []))}) &middot; Original Package</span>
  <ul style="margin:0.25rem 0 0 1.1rem; padding:0; font-size:0.76rem; color:#0F172A;">{inc_html}</ul>
</div>
<div class="m-card-amber" style="padding:0.65rem 0.8rem;">
  <span class="m-pill pill-amber">Excluded Services ({len(card.get('excluded_services', []))}) &middot; May Require Additional Payment</span>
  <ul style="margin:0.25rem 0 0 1.1rem; padding:0; font-size:0.76rem; color:#0F172A;">{exc_html}</ul>
  <p class="m-small" style="margin-top:0.3rem;"><strong>Package Status:</strong> {card['package_status']} &bull; <strong>Expiry Date:</strong> {card['expiry_date']} &bull; <strong>Visits:</strong> {card['completed_visits']}/{card['total_visits']} completed ({card['remaining_visits']} remaining)</p>
</div>
""",
        unsafe_allow_html=True,
    )
