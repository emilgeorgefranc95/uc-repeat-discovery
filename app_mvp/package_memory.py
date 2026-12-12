"""Package Memory — Incremental, Self-Contained Module for UC HomePulse AI.

Stores customer-owned multi-visit service packages with preserved original terms
(inclusions, exclusions, expiry, and automatically calculated remaining visits),
serializes package context for HomePulse AI without modifying core prompts for
users without packages, and provides the simulated Sneha test scenario.
"""

from __future__ import annotations

import copy
from datetime import date, datetime, timedelta, timezone
from typing import Any

SNEHA_PACKAGE_TEST_KEY = "Sneha – Package Memory Test"
_IST = timezone(timedelta(hours=5, minutes=30))


def today_ist() -> date:
    """Return consistent calendar date in IST (UTC+05:30) to prevent UTC/local off-by-one drift."""
    return datetime.now(_IST).date()


def format_readable_date(val: str) -> str:
    """Return 'YYYY-MM-DD (Month DD, YYYY)' for unambiguous date rendering across UI & AI."""
    parsed = _parse_iso_date(val)
    if parsed is None:
        return val.strip() or "Not recorded"
    return f"{parsed.isoformat()} ({parsed.strftime('%B %d, %Y').replace(' 0', ' ')})"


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
    """Derive package status automatically from expiry date and remaining visits (IST calendar date)."""
    exp = _parse_iso_date(expiry_date)
    ref = as_of or today_ist()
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
        "daily_maid": "Not shared yet",
        "home_custom_note": (
            "Simulated Package Memory test profile (not verified actual purchase records). "
            "Tracks original multi-visit package inclusions and exclusions."
        ),
        "appliances": ["AC", "Kitchen Chimney", "Washing Machine", "Modular Kitchen Cabinets"],
        "appliance_custom_note": "Wants clear visibility on original package inclusions vs exclusions.",
        "update_pref": "Past service record, scope & preferred pro alerts",
        "update_custom_note": "No sales calls or booking pressure; allow skipping right now if not ready.",
        "past_bookings": [
            {
                "category": "Cleaning & Pest Control",
                "service": "Full Home Deep Cleaning (Simulated Pack History)",
                "days_ago": 180,
                "included_note": "Floors, bathrooms, exterior kitchen cabinets, windows, ceiling fans.",
                "excluded_note": "Interior cabinets, heavy chimney dismantling, and balcony pigeon-net/paint scraping were excluded.",
                "pro_note": "Visit count and expiry status are tracked in Package Memory.",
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

    ref = as_of or today_ist()
    blocks: list[str] = []
    for idx, raw in enumerate(packages, start=1):
        p = normalize_package(raw, as_of=ref)
        sim_tag = " [SIMULATED TEST DATA]" if p["is_simulated"] else ""
        inc_lines = "\n".join(f"    {i}. {item}" for i, item in enumerate(p["original_inclusions"], start=1)) or "    None recorded"
        exc_lines = "\n".join(f"    {i}. {item}" for i, item in enumerate(p["original_exclusions"], start=1)) or "    None recorded"
        blocks.append(
            f"- Package #{idx}: {p['package_name']}{sim_tag}\n"
            f"  Category: {p['service_category']}\n"
            f"  Package Status: {p['package_status']}\n"
            f"  Purchase Date: {format_readable_date(p['purchase_date'])}\n"
            f"  EXACT Package Expiry Date: {format_readable_date(p['expiry_date'])}\n"
            f"  Visits: {p['total_visits']} purchased | {p['completed_visits']} completed | {p['remaining_visits']} remaining\n"
            f"  Original Inclusions ({len(p['original_inclusions'])} items — ALREADY COVERED, NO EXTRA CHARGE):\n{inc_lines}\n"
            f"  Original Exclusions ({len(p['original_exclusions'])} items — NOT INCLUDED, MAY REQUIRE ADDITIONAL PAYMENT):\n{exc_lines}\n"
            f"  Preservation Note: {p['catalogue_note']}"
        )

    return (
        f"\n\nSTORED MULTI-VISIT PACKAGES (PACKAGE MEMORY — AUTHORITATIVE SOURCE; Today's Reference Date in IST: {format_readable_date(ref.isoformat())}):\n"
        + "\n".join(blocks)
        + "\n\nPACKAGE MEMORY RULES (STRICT — FOLLOW WHEN PACKAGES ARE PRESENT):\n"
        "- Always use the exact stored package inclusions, exclusions, visit counts, status, and EXACT Package Expiry Date above instead of guessing.\n"
        "- COMPLETE LIST RULE: Whenever the user asks about package inclusions and/or exclusions, you MUST write ALL stored items verbatim DIRECTLY INSIDE plain_explanation or diy_or_next_step (never just say 'see below'), clearly separated under 'Included Services:' (all items) and 'Excluded Services:' (all items), preserving original wording and conditions.\n"
        "- DATE ACCURACY RULE: Always state the EXACT Package Expiry Date verbatim (e.g., 2026-12-11 / December 11, 2026) consistently in both your response and context_signals_used. NEVER confuse Today's Reference Date with the Package Expiry Date.\n"
        "- ZERO UNSUPPORTED ASSUMPTIONS RULE: When answering Package Memory questions, use ONLY stored Package Memory facts and what the user explicitly asked. NEVER assume or mention a daily maid or any unstated household arrangement in your response OR in context_signals_used. If a detail is unavailable, explicitly say it is unknown.\n"
        "- NEVER recommend an already-included item as an additional paid service.\n"
        "- NEVER say or imply that Original Exclusions are covered by a package visit — package visits cover ONLY Original Inclusions, and Original Exclusions may require additional payment.\n"
        "- NEVER invent inclusions, exclusions, or expiry dates not listed above, and NEVER mark a visit completed unless explicitly recorded.\n"
        "- If a package is Expired or has 0 remaining visits, state that clearly and do NOT pressure the user to book a replacement.\n"
        "- If the user asks to skip, delay, or chooses not to book right now, call `advise_no_booking_needed` respectfully with ZERO booking pressure."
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

    ref = as_of or today_ist()
    p = normalize_package(pkgs[0], as_of=ref)
    exp_lbl = format_readable_date(p["expiry_date"])
    inc_numbered = " | ".join(f"{i}. {item}" for i, item in enumerate(p["original_inclusions"], start=1)) or "None recorded"
    exc_numbered = " | ".join(f"{i}. {item}" for i, item in enumerate(p["original_exclusions"], start=1)) or "None recorded"
    status_line = (
        f"Expired on {exp_lbl} with {p['completed_visits']} of {p['total_visits']} visits completed ({p['remaining_visits']} remaining)"
        if p["package_status"] == "Expired"
        else f"{p['package_status']} until {exp_lbl} with {p['completed_visits']} of {p['total_visits']} visits completed ({p['remaining_visits']} remaining)"
    )

    # Expired or 0 remaining visits — honest status & full original scope without booking pressure
    if p["package_status"] == "Expired" or p["remaining_visits"] <= 0:
        return {
            "tool": "advise_no_booking_needed",
            "args": {
                "headline": f"Package '{p['package_name']}' is {p['package_status']} ({p['remaining_visits']} of {p['total_visits']} visits remaining)",
                "verdict_type": "SKIP_NOT_NEEDED",
                "plain_explanation": (
                    f"Status: {status_line}. "
                    f"Included Services: {inc_numbered}. "
                    f"Excluded Services (may require additional payment): {exc_numbered}."
                ),
                "diy_or_next_step": (
                    "No additional visits can be recorded on this package, and there is no pressure to book a new service right now unless you need one."
                ),
                "suggested_chore_to_save": "",
                "context_signals_used": [
                    f"Package: {p['package_name']}",
                    f"Expiry Date: {exp_lbl}",
                    f"Status: {p['package_status']} ({p['completed_visits']}/{p['total_visits']} completed, {p['remaining_visits']} remaining)",
                ],
            },
            "model_used": f"fallback ({reason})",
            "latency_ms": 0,
        }

    # Scenario 6: Active package, user chooses NOT to book right now (zero booking pressure!)
    if any(w in msg for w in ("not book", "don't want to book", "dont want to book", "wait", "skip", "not ready", "later", "pressure")):
        return {
            "tool": "advise_no_booking_needed",
            "args": {
                "headline": "No rush at all — you can hold off on booking right now",
                "verdict_type": "SKIP_NOT_NEEDED",
                "plain_explanation": (
                    f"You have complete flexibility to wait. Your stored package '{p['package_name']}' is {status_line}. "
                    "No visit has been marked completed."
                ),
                "diy_or_next_step": (
                    f"Come back whenever it suits your schedule before {exp_lbl}. "
                    "Your original package inclusions and exclusions stay saved here."
                ),
                "suggested_chore_to_save": "",
                "context_signals_used": [
                    f"Package: {p['package_name']}",
                    f"Expiry Date: {exp_lbl}",
                    f"Status: {p['package_status']} ({p['remaining_visits']} remaining)",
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
                            "while interior cabinet cleaning is listed under Excluded Services and may require additional payment."
                        ),
                        "usually_included": f"Included Services (already covered): {inc_numbered}",
                        "usually_extra": f"Excluded Services (may require additional payment): {exc_numbered}",
                    }
                ],
                "intentionally_skipped": (
                    "Did NOT recommend any already-included services as paid add-ons."
                ),
                "before_pro_arrives_tip": (
                    f"Package status: {status_line}. "
                    "Empty cabinets beforehand if you choose to add interior cabinet cleaning."
                ),
                "context_signals_used": [
                    f"Package: {p['package_name']}",
                    f"Expiry Date: {exp_lbl}",
                    f"Remaining visits: {p['remaining_visits']}",
                ],
            },
            "model_used": f"fallback ({reason})",
            "latency_ms": 0,
        }

    # Scenarios 1, 2, 3, 5: Checking inclusions, exclusions, remaining visits, or validity
    return {
        "tool": "advise_no_booking_needed",
        "args": {
            "headline": f"Package '{p['package_name']}' — {p['package_status']} ({p['remaining_visits']} of {p['total_visits']} visit left)",
            "verdict_type": "SKIP_NOT_NEEDED",
            "plain_explanation": (
                f"Status: {status_line}. "
                f"Included Services: {inc_numbered}. "
                f"Excluded Services (may require additional payment): {exc_numbered}."
            ),
            "diy_or_next_step": (
                f"Book only when you are ready before {exp_lbl}; no visit is marked completed unless you explicitly record it."
            ),
            "suggested_chore_to_save": "",
            "context_signals_used": [
                f"Package: {p['package_name']}",
                f"Expiry Date: {exp_lbl}",
                f"Visits: {p['completed_visits']}/{p['total_visits']} completed, {p['remaining_visits']} remaining",
            ],
        },
        "model_used": f"fallback ({reason})",
        "latency_ms": 0,
    }


def enrich_package_ai_response(
    user_message: str,
    state: dict[str, Any],
    result: dict[str, Any],
    as_of: date | None = None,
) -> dict[str, Any]:
    """Post-check guardrail for Package Memory responses (strictly a no-op when user has no packages).

    Ensures:
    1. When the user explicitly asks about inclusions/exclusions/scope, ALL stored
       original inclusions and exclusions are preserved verbatim without omission.
    2. Agent Decision Trace (`context_signals_used`) strips any unsupported 'maid' assumption
       when daily_maid is 'Not shared yet' and includes the exact stored expiry date.
    """
    pkgs = state.get("packages") or []
    if not pkgs:
        return result

    msg = user_message.lower()
    pkg_query = any(
        k in msg
        for k in (
            "package", "pack", "includ", "exclud", "visit", "remaining",
            "valid", "expir", "cabinet", "interior", "scope",
        )
    )
    if not pkg_query:
        return result

    ref = as_of or today_ist()
    p = normalize_package(pkgs[0], as_of=ref)
    exp_lbl = format_readable_date(p["expiry_date"])
    args = result.setdefault("args", {})

    # 1. Clean Agent Decision Trace: remove unsupported maid assumptions if not shared, pin exact expiry date
    signals = [str(s) for s in (args.get("context_signals_used") or [])]
    if str(state.get("daily_maid", "")).lower().startswith("not shared"):
        signals = [s for s in signals if "maid" not in s.lower()]
    if not any(p["expiry_date"] in s for s in signals):
        signals.append(f"Stored Package Expiry Date: {exp_lbl} (Status: {p['package_status']})")
    args["context_signals_used"] = signals

    # Avoid unsolicited "Save to Pending Chores" prompt on Package Memory skip/restraint responses
    if result.get("tool") == "advise_no_booking_needed":
        args["suggested_chore_to_save"] = ""

    # 2. If user asked about inclusions or exclusions, guarantee complete verbatim items are present
    asks_scope = any(k in msg for k in ("includ", "exclud", "scope", "what was in", "details"))
    if asks_scope:
        inc_lines = "\n".join(f"{i}. {item}" for i, item in enumerate(p["original_inclusions"], start=1))
        exc_lines = "\n".join(f"{i}. {item}" for i, item in enumerate(p["original_exclusions"], start=1))
        existing_blob = (str(args.get("plain_explanation", "")) + " " + str(args.get("diy_or_next_step", ""))).lower()
        missing_any = any(item[:18].lower() not in existing_blob for item in (p["original_inclusions"] + p["original_exclusions"]))
        if missing_any:
            scope_block = (
                f"Included Services ({len(p['original_inclusions'])}):\n{inc_lines}\n\n"
                f"Excluded Services — May Require Additional Payment ({len(p['original_exclusions'])}):\n{exc_lines}"
            )
            if "plain_explanation" in args:
                args["plain_explanation"] = (str(args["plain_explanation"]).strip() + "\n\n" + scope_block).strip()
        result["package_scope_card"] = {
            "package_name": p["package_name"],
            "package_status": p["package_status"],
            "expiry_date": exp_lbl,
            "completed_visits": p["completed_visits"],
            "total_visits": p["total_visits"],
            "remaining_visits": p["remaining_visits"],
            "included_services": list(p["original_inclusions"]),
            "excluded_services": list(p["original_exclusions"]),
        }

    return result
