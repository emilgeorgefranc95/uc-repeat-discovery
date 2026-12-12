"""Package Memory — Incremental, Self-Contained Module for UC HomePulse AI.

Stores customer-owned multi-visit service packages with preserved original terms
(inclusions, exclusions, expiry, and automatically calculated remaining visits),
serializes package context for HomePulse AI without modifying core prompts for
users without packages, and provides the simulated Sneha test scenario.
"""

from __future__ import annotations

import copy
from datetime import date, datetime
from typing import Any

SNEHA_PACKAGE_TEST_KEY = "Sneha – Package Memory Test"


def _parse_iso_date(val: str) -> date | None:
    if not isinstance(val, str) or not val.strip():
        return None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(val.strip(), fmt).date()
        except ValueError:
            continue
    return None


def compute_remaining_visits(total_visits: int, completed_visits: int) -> int:
    """Remaining visits = Total visits - Completed visits (clamped at >= 0)."""
    total = max(0, int(total_visits))
    completed = max(0, min(total, int(completed_visits)))
    return total - completed


def compute_package_status(
    total_visits: int,
    completed_visits: int,
    expiry_date: str,
    as_of: date | None = None,
) -> str:
    """Derive package status automatically from expiry date and remaining visits."""
    exp = _parse_iso_date(expiry_date)
    ref = as_of or date.today()
    if exp is not None and exp < ref:
        return "Expired"
    remaining = compute_remaining_visits(total_visits, completed_visits)
    if remaining <= 0:
        return "Completed"
    return "Active"


def normalize_package(raw: dict[str, Any], as_of: date | None = None) -> dict[str, Any]:
    """Return a clean package record with auto-calculated remaining_visits & status."""
    total = max(1, int(raw.get("total_visits", 1)))
    completed = max(0, min(total, int(raw.get("completed_visits", 0))))
    remaining = compute_remaining_visits(total, completed)
    expiry_str = str(raw.get("expiry_date", "")).strip()
    status = compute_package_status(total, completed, expiry_str, as_of=as_of)

    inclusions = [str(x).strip() for x in (raw.get("original_inclusions") or []) if str(x).strip()]
    exclusions = [str(x).strip() for x in (raw.get("original_exclusions") or []) if str(x).strip()]

    return {
        "package_name": str(raw.get("package_name", "Multi-Visit Service Package")).strip(),
        "service_category": str(raw.get("service_category", "Cleaning & Pest Control")).strip(),
        "purchase_date": str(raw.get("purchase_date", "")).strip(),
        "total_visits": total,
        "completed_visits": completed,
        "remaining_visits": remaining,
        "expiry_date": expiry_str,
        "original_inclusions": inclusions,
        "original_exclusions": exclusions,
        "package_status": status,
        "catalogue_note": str(
            raw.get(
                "catalogue_note",
                "Original package terms preserved even if current Urban Company catalogue offerings change.",
            )
        ).strip(),
        "is_simulated": bool(raw.get("is_simulated", False)),
    }


def record_visit_completed(pkg: dict[str, Any], as_of: date | None = None) -> dict[str, Any]:
    """Explicitly record 1 completed visit (blocked if expired or already at 0 remaining)."""
    updated = copy.deepcopy(pkg)
    total = max(1, int(updated.get("total_visits", 1)))
    completed = max(0, int(updated.get("completed_visits", 0)))
    status = compute_package_status(total, completed, str(updated.get("expiry_date", "")), as_of=as_of)
    if status != "Expired" and completed < total:
        updated["completed_visits"] = completed + 1
    return normalize_package(updated, as_of=as_of)


def get_sneha_test_persona() -> dict[str, Any]:
    """Simulated test profile for validating Package Memory (clearly labelled simulated)."""
    sim_pkg = normalize_package(
        {
            "package_name": "Full Home Deep Cleaning – 2-Visit Pack (Simulated)",
            "service_category": "Cleaning & Pest Control",
            "purchase_date": "2026-06-15",
            "total_visits": 2,
            "completed_visits": 2,
            "expiry_date": "2026-12-11",
            "original_inclusions": [
                "Floor machine scrubbing and sanitization (all rooms)",
                "Exterior wiping of kitchen cabinets, countertops, and backsplash tiles",
                "Bathroom tile scrubbing, WC cleaning, and tap descaling",
                "Window glass, window tracks, ceiling fans, and cobweb removal",
            ],
            "original_exclusions": [
                "Interior cleaning of kitchen and wardrobe cabinets (requires emptying)",
                "Heavy kitchen chimney dismantling and internal oil degreasing",
                "Balcony pigeon-net scrubbing or paint-stain scraping",
            ],
            "catalogue_note": (
                "Simulated test package inspired by multi-visit cleaning pack feedback "
                "(not Sneha's verified actual purchase details). Original terms are preserved "
                "even if current Urban Company catalogue packages change."
            ),
            "is_simulated": True,
        }
    )

    return {
        "label": "Sneha – Package Memory Test (Simulated Package Data)",
        "profile_completed": True,
        "household_type": "Family with kids",
        "home_type": "2-3BHK Apartment",
        "city": "Bengaluru",
        "season": "Regular Week",
        "daily_maid": "Yes (daily sweeping, mopping, dishes)",
        "home_custom_note": (
            "Simulated Package Memory test profile (not verified actual purchase records). "
            "Tracks original multi-visit package inclusions and exclusions before the next visit."
        ),
        "appliances": ["AC", "Kitchen Chimney", "Washing Machine", "Modular Kitchen Cabinets"],
        "appliance_custom_note": "Wants clear visibility on cabinet exterior vs interior before booking the remaining visit.",
        "update_pref": "Past service record, scope & preferred pro alerts",
        "update_custom_note": "No sales calls or booking pressure; allow skipping right now if not ready.",
        "past_bookings": [
            {
                "category": "Cleaning & Pest Control",
                "service": "Full Home Deep Cleaning (Visit 1 of 2 – Simulated)",
                "days_ago": 180,
                "included_note": "Floors, bathrooms, exterior kitchen cabinets, windows, ceiling fans.",
                "excluded_note": "Interior cabinets and chimney dismantling were not part of the original pack.",
                "pro_note": "Visit 1 completed smoothly; 1 visit still remaining in the simulated pack.",
            }
        ],
        "pending_chores": [],
        "packages": [sim_pkg],
    }


def format_packages_for_ai(packages: list[dict[str, Any]] | None, as_of: date | None = None) -> str:
    """Format stored Package Memory context for HomePulse AI.

    Returns an empty string when no packages exist so users without packages see
    zero prompt changes and identical existing behavior.
    """
    if not packages:
        return ""

    ref = as_of or date.today()
    blocks: list[str] = []
    for idx, raw in enumerate(packages, start=1):
        p = normalize_package(raw, as_of=ref)
        sim_tag = " [SIMULATED TEST DATA]" if p["is_simulated"] else ""
        inc_txt = "; ".join(p["original_inclusions"]) if p["original_inclusions"] else "Not recorded"
        exc_txt = "; ".join(p["original_exclusions"]) if p["original_exclusions"] else "Not recorded"
        blocks.append(
            f"- Package #{idx}: {p['package_name']}{sim_tag}\n"
            f"  Category: {p['service_category']} | Status (as of {ref.isoformat()}): {p['package_status']}\n"
            f"  Purchased: {p['purchase_date']} | Expires: {p['expiry_date']}\n"
            f"  Visits: {p['total_visits']} purchased | {p['completed_visits']} completed | {p['remaining_visits']} remaining\n"
            f"  Original Inclusions (ALREADY COVERED — NO EXTRA CHARGE): {inc_txt}\n"
            f"  Original Exclusions (NOT INCLUDED — MAY REQUIRE ADDITIONAL PAYMENT): {exc_txt}\n"
            f"  Preservation Note: {p['catalogue_note']}"
        )

    return (
        "\n\nSTORED MULTI-VISIT PACKAGES (PACKAGE MEMORY — AUTHORITATIVE SOURCE):\n"
        + "\n".join(blocks)
        + "\n\nPACKAGE MEMORY RULES (STRICT — FOLLOW WHEN PACKAGES ARE PRESENT):\n"
        "- Always use the exact stored package inclusions, exclusions, visit counts, and expiry date above instead of guessing.\n"
        "- NEVER recommend an already-included item as an additional paid service.\n"
        "- NEVER say or imply that Original Exclusions (such as interior cabinet cleaning or chimney dismantling) are covered by the remaining visit or 'remaining scope' — the remaining visit covers ONLY the Original Inclusions, and any Original Exclusion may require additional payment if added.\n"
        "- NEVER invent inclusions, exclusions, or expiry dates not listed above.\n"
        "- NEVER mark a visit as completed unless the user explicitly recorded completion.\n"
        "- Clearly distinguish services ALREADY INCLUDED in the original package vs services that MAY REQUIRE ADDITIONAL PAYMENT.\n"
        "- If the user asks to skip, delay, or chooses not to book right now, call `advise_no_booking_needed` respectfully with ZERO booking pressure (and remind them of their exact remaining visits and expiry date calmly)."
    )


def package_fallback_response(
    user_message: str,
    state: dict[str, Any],
    reason: str,
    as_of: date | None = None,
) -> dict[str, Any] | None:
    """Deterministic fallback specifically for package-memory questions when live Gemini is unavailable.

    Returns None for non-package questions so existing fallback behavior stays 100% untouched.
    """
    pkgs = state.get("packages") or []
    if not pkgs:
        return None

    msg = user_message.lower()
    pkg_keywords = (
        "package", "pack", "included", "excluded", "inclusion", "exclusion",
        "visits left", "visit left", "remaining", "valid", "expir", "cabinet",
        "interior", "next visit", "next cleaning", "don't want to book",
        "not book", "wait to book", "book right now", "skip for now",
    )
    if not any(k in msg for k in pkg_keywords):
        return None

    ref = as_of or date.today()
    p = normalize_package(pkgs[0], as_of=ref)
    inc_str = ", ".join(p["original_inclusions"]) if p["original_inclusions"] else "Not recorded"
    exc_str = ", ".join(p["original_exclusions"]) if p["original_exclusions"] else "Not recorded"

    # Scenario 6: User chooses NOT to book right now (zero booking pressure!)
    if any(w in msg for w in ("not book", "don't want to book", "dont want to book", "wait", "skip", "not ready", "later", "pressure")):
        return {
            "tool": "advise_no_booking_needed",
            "args": {
                "headline": "No rush at all — you can hold off on booking right now",
                "verdict_type": "SKIP_NOT_NEEDED",
                "plain_explanation": (
                    f"You have complete flexibility to wait. Your stored package '{p['package_name']}' is currently "
                    f"{p['package_status']} with {p['remaining_visits']} of {p['total_visits']} visit(s) remaining "
                    f"and is valid until {p['expiry_date']}. No visit has been marked completed."
                ),
                "diy_or_next_step": (
                    f"Come back whenever it suits your schedule before {p['expiry_date']}. "
                    "Your original package inclusions and exclusions stay saved here."
                ),
                "suggested_chore_to_save": "",
                "context_signals_used": [
                    f"Package: {p['package_name']}",
                    f"Status: {p['package_status']} ({p['remaining_visits']} remaining, expires {p['expiry_date']})",
                    "Zero booking pressure respected",
                ],
            },
            "model_used": f"fallback ({reason})",
            "latency_ms": 0,
        }

    # Scenario 4: Adding an excluded service (e.g., interior cabinet cleaning) to the next visit
    if any(w in msg for w in ("add", "interior", "cabinet", "chimney", "extra")):
        return {
            "tool": "plan_smart_clubbing",
            "args": {
                "headline": f"Yes, you can add excluded items as paid add-ons alongside your {p['remaining_visits']} remaining visit",
                "clubbing_rationale": (
                    "Same-specialist cleaning visit: adding excluded items upfront avoids on-site surprises "
                    "while keeping everything already included in your original package at no extra charge."
                ),
                "recommended_club_items": [
                    {
                        "category": p["service_category"],
                        "service_name": "Excluded Add-On (e.g., Interior Cabinet Cleaning)",
                        "why_it_fits_your_home": (
                            f"Your original package '{p['package_name']}' already covers exterior cabinets, "
                            "while interior cabinet cleaning is listed under Original Exclusions and may require additional payment."
                        ),
                        "usually_included": f"Already covered in your original pack (no extra charge): {inc_str}",
                        "usually_extra": f"May require additional payment (not in original pack): {exc_str}",
                    }
                ],
                "intentionally_skipped": (
                    "Did NOT recommend any already-included items (like floor scrubbing, bathroom cleaning, "
                    "or exterior cabinet wiping) as paid add-ons."
                ),
                "before_pro_arrives_tip": (
                    f"Package status: {p['package_status']} ({p['remaining_visits']} visit remaining, expires {p['expiry_date']}). "
                    "Empty cabinets beforehand if you choose to add interior cabinet cleaning."
                ),
                "context_signals_used": [
                    f"Package: {p['package_name']}",
                    f"Remaining visits: {p['remaining_visits']} (valid until {p['expiry_date']})",
                    "Distinguished original inclusions vs paid exclusions",
                ],
            },
            "model_used": f"fallback ({reason})",
            "latency_ms": 0,
        }

    # Scenarios 1, 2, 3, 5: Checking inclusions, exclusions, remaining visits, or validity
    return {
        "tool": "recommend_cross_category_next",
        "args": {
            "headline": f"Your package '{p['package_name']}' is {p['package_status']} ({p['remaining_visits']} of {p['total_visits']} visit left)",
            "recommendations": [
                {
                    "category": p["service_category"],
                    "service_name": f"{p['package_name']} — {p['remaining_visits']} Visit Remaining (Valid until {p['expiry_date']})",
                    "why_now": (
                        f"Purchased on {p['purchase_date']} with {p['completed_visits']} completed and "
                        f"{p['remaining_visits']} remaining (status: {p['package_status']} until {p['expiry_date']}). "
                        "Book only when you are ready; no visit is marked completed unless you record it."
                    ),
                    "usually_included": f"Included in original package (already paid): {inc_str}",
                    "usually_extra": f"Excluded from original package (may require additional payment): {exc_str}",
                }
            ],
            "intentionally_skipped": (
                "No unnecessary paid add-ons pushed; already-included original package tasks are never pitched as extras."
            ),
            "context_signals_used": [
                f"Package: {p['package_name']}",
                f"Visits: {p['completed_visits']}/{p['total_visits']} completed, {p['remaining_visits']} left",
                f"Validity: {p['package_status']} (expires {p['expiry_date']})",
            ],
        },
        "model_used": f"fallback ({reason})",
        "latency_ms": 0,
    }
