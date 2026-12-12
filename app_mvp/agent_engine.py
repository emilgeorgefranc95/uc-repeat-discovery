"""UC HomePulse AI — Customer-Side Multi-Tool Agent Engine.

Constraints (strictly enforced):
- 100% customer-side: works strictly from user-entered home context, past service notes,
  and public Indian home-maintenance knowledge.
- Never scrapes Urban Company, never books services, never logs into UC accounts.
- Never recommends discounts, coupons, memberships, price cuts, or InstaHelp.
- Uses Gemini REST API with native Function Calling + Vision (no extra pip dependencies).
"""

from __future__ import annotations

import base64
import json
import os
import time
from typing import Any

import requests
from dotenv import load_dotenv

import package_memory as pm

load_dotenv()

# Public-knowledge catalog matching Urban Company's real core categories (InstaHelp excluded per brief)
CORE_CATEGORIES: dict[str, dict[str, Any]] = {
    "Cleaning & Pest Control": {
        "short": "Bathroom, kitchen, sofa, full home & pest control",
        "icon": "🧹",
        "eta_badge": "Core",
        "sub_buckets": ["Bathroom & Kitchen Cleaning", "Full Home Deep Cleaning", "Sofa & Carpet Cleaning", "Pest Control"],
        "typical_cycle_days": 150,
        "maid_covers_routine": True,
        "usually_included": [
            "Machine scrubbing of floors, tiles, and bathroom fittings",
            "Exterior wiping of kitchen cabinets, counters, and tiles",
            "Window glass, tracks, ceiling fans, and cobweb removal",
        ],
        "usually_extra": [
            "Interior emptying & cleaning of kitchen/wardrobe cabinets",
            "Heavy oil/grease chimney dismantling or appliance interiors",
            "Separate pest gel / termite drilling unless added to cart",
        ],
        "common_clubbing_pairs": [
            "Sofa / mattress shampooing (uses machine extraction daily maids lack)",
            "Kitchen chimney & exhaust degreasing",
            "Bathroom hard-water descaling or kitchen gel pest control (after cleaning)",
        ],
    },
    "Electrician, Plumber & Carpenter": {
        "short": "Taps, leaks, switches, fans, fittings & repairs",
        "icon": "🔧",
        "eta_badge": "Core",
        "sub_buckets": ["Plumbing (Taps, Pipes, Basin)", "Electrical (Switches, Fans, Lights)", "Carpentry (Hinges, Locks, Doors)"],
        "typical_cycle_days": 90,
        "maid_covers_routine": False,
        "usually_included": [
            "Diagnosis and labor for standard fixture repair or replacement",
            "Minor tightening, washer change, or standard switch replacement",
        ],
        "usually_extra": [
            "Spare parts, branded valves, conceal-pipe wall breaking, or wiring rolls",
            "Additional fixtures added on-site beyond the booked task count",
        ],
        "common_clubbing_pairs": [
            "Combine 2–3 small fixes (dripping tap + loose switch + noisy exhaust fan) in one visit",
            "Pair geyser safety check with bathroom mixer/tap maintenance",
        ],
    },
    "AC & Appliance Repair": {
        "short": "AC foam-jet service, RO, washing machine, fridge, geyser",
        "icon": "❄️",
        "eta_badge": "Core",
        "sub_buckets": ["AC Service & Repair", "Washing Machine", "Water Purifier (RO)", "Kitchen Chimney & Geyser"],
        "typical_cycle_days": 180,
        "maid_covers_routine": False,
        "usually_included": [
            "Foam-jet coil & filter cleaning (for AC servicing) or standard inspection",
            "Basic drainage line flush and airflow/cooling check",
        ],
        "usually_extra": [
            "Gas top-up/refill (only after verified leak test), PCB/capacitor or spare parts",
            "Pipe insulation replacement or outdoor-unit bracket work",
        ],
        "common_clubbing_pairs": [
            "Service all home ACs together before summer/monsoon",
            "Pair RO filter check with kitchen chimney degreasing",
        ],
    },
    "Painting & Upgrade": {
        "short": "Peeling putty, wall dampness touch-up, room painting",
        "icon": "🎨",
        "eta_badge": "",
        "sub_buckets": ["Wall Putty & Touch-Up", "Room / Full Home Painting", "Waterproofing Assessment"],
        "typical_cycle_days": 365,
        "maid_covers_routine": False,
        "usually_included": [
            "Site measurement, surface assessment, and written scope estimate",
            "Scraping loose paint, primer + putty coat, and finish coats per quote",
        ],
        "usually_extra": [
            "Root waterproofing for active external/bathroom pipe seepage",
            "Heavy furniture shifting or woodwork/enamel polishing unless added",
        ],
        "common_clubbing_pairs": [
            "Check nearby bathroom/balcony plumbing seal first if dampness is causing peeling putty",
            "Pair post-paint dust cleanup with deep cleaning after drying",
        ],
    },
    "Wall Makeover": {
        "short": "Wall panels, accent textures, damp-cover finishes",
        "icon": "🧱",
        "eta_badge": "",
        "sub_buckets": ["Accent Wall Panels", "Texture Finish", "Living Room Refresh"],
        "typical_cycle_days": 365,
        "maid_covers_routine": False,
        "usually_included": [
            "Design consultation, wall measurement, and surface readiness check",
        ],
        "usually_extra": [
            "Dampness repair/waterproofing or electrical point shifting before paneling",
        ],
        "common_clubbing_pairs": [
            "Verify zero active wall seepage before panel installation",
        ],
    },
    "Women's Salon & Spa": {
        "short": "At-home salon, grooming, facial, waxing & spa",
        "icon": "💆‍♀️",
        "eta_badge": "Core",
        "sub_buckets": ["Salon Classic / Prime", "Spa & Massage", "Hair & Skincare"],
        "typical_cycle_days": 45,
        "maid_covers_routine": False,
        "usually_included": [
            "Single-use hygiene consumables, sanitized tools, and post-session cleanup",
        ],
        "usually_extra": [
            "Add-on treatments, brand upgrades, or extra family members",
        ],
        "common_clubbing_pairs": [
            "Bundle routine grooming + skincare/massage in one slot before events/festivals",
        ],
    },
    "Men's Salon & Massage": {
        "short": "Haircut, beard grooming, detox facial & massage",
        "icon": "✂️",
        "eta_badge": "Core",
        "sub_buckets": ["Haircut & Beard", "Massage & Stress Relief", "Cleanup & Pedicure"],
        "typical_cycle_days": 40,
        "maid_covers_routine": False,
        "usually_included": [
            "Sanitized tools, disposable cape, and post-haircut floor cleanup",
        ],
        "usually_extra": [
            "Add-on head massage, detan, or styling treatments",
        ],
        "common_clubbing_pairs": [
            "Pair haircut with quick detan or head massage before weekends/events",
        ],
    },
}

DEMO_PERSONAS: dict[str, dict[str, Any]] = {
    "Start Fresh (Blank Home — Recommended)": {
        "label": "Start Fresh (Enter Your Own Real Home)",
        "profile_completed": False,
        "household_type": "Not shared yet",
        "home_type": "Not shared yet",
        "city": "Bengaluru",
        "season": "Not shared yet",
        "daily_maid": "Not shared yet",
        "home_custom_note": "",
        "appliances": [],
        "appliance_custom_note": "",
        "update_pref": "Home-matched upkeep alerts (RO / AC / seasonal, zero coupon spam)",
        "update_custom_note": "",
        "past_bookings": [],
        "pending_chores": [],
    },
    "Demo A: Lapsed Cleaning (2BHK · 110d ago)": {
        "label": "Demo A: Lapsed · Home Cleaning 110d ago",
        "profile_completed": True,
        "household_type": "Family with elderly parents",
        "home_type": "2-3BHK Apartment",
        "city": "Bengaluru",
        "season": "Pre-Festival / Guests Coming",
        "daily_maid": "Yes (daily sweeping, mopping, dishes)",
        "home_custom_note": "2BHK apartment; regular maid cleans daily, UC used for occasional deep cleans.",
        "appliances": ["AC", "Kitchen Chimney", "RO Purifier", "Ceiling Fans & Lights", "Sofa / Upholstery"],
        "appliance_custom_note": "Fabric sofa + 4 ceiling fans; 3-year-old RO purifier and 2 ACs (last service dates not logged yet).",
        "update_pref": "Cross-category & clubbing tips before festivals or guests",
        "update_custom_note": "Only want to know what related services can be clubbed when I book.",
        "past_bookings": [
            {
                "category": "Cleaning & Pest Control",
                "service": "Full Home Deep Cleaning",
                "days_ago": 110,
                "included_note": "Floors, bathrooms, fans, exterior kitchen wipe.",
                "excluded_note": "Sofa shampooing & inside kitchen cabinets were not included.",
                "pro_note": "Preferred 1st deep-cleaning pro (was unavailable twice when re-checking).",
            }
        ],
        "pending_chores": ["Living room ceiling fans dusty", "Fabric sofa has light stains"],
    },
    "Demo B: Returning Family (3BHK · 8+ Bookings)": {
        "label": "Demo B: Returning · 8+ Bookings · Scope & Small Jobs",
        "profile_completed": True,
        "household_type": "Family with kids",
        "home_type": "2-3BHK Apartment",
        "city": "Bengaluru",
        "season": "Regular Week",
        "daily_maid": "Yes (daily sweeping, mopping, dishes)",
        "home_custom_note": "Family with kids/elders; bought multi-visit cleaning packs; hates sales calls.",
        "appliances": ["AC", "Kitchen Chimney", "Washing Machine", "Geyser", "Modular Kitchen Cabinets"],
        "appliance_custom_note": "Want clarity on cabinet exterior vs. interior before pro arrives.",
        "update_pref": "Past service record, scope & preferred pro alerts",
        "update_custom_note": "Personalize strictly from my past bookings — zero sales calls.",
        "past_bookings": [
            {
                "category": "Cleaning & Pest Control",
                "service": "Full Home Deep Cleaning (Visit 1 of 2)",
                "days_ago": 65,
                "included_note": "Floors, bathrooms, kitchen counter, exterior cabinet wipe.",
                "excluded_note": "Cabinet interiors & heavy chimney grease were excluded.",
                "pro_note": "Good overall; had minor missed corners fixed after follow-up.",
            },
            {
                "category": "Cleaning & Pest Control",
                "service": "Bathroom Maintenance Clean",
                "days_ago": 25,
                "included_note": "Tiles, WC, mirror, tap descaling.",
                "excluded_note": "Exhaust fan dismantling excluded.",
                "pro_note": "Smooth weekday visit.",
            },
        ],
        "pending_chores": ["Slowly dripping kitchen tap"],
    },
    "Demo C: Anti-Spam Couple (2BHK · Muted Promos)": {
        "label": "Demo C: Returned · Muted Coupon Spam",
        "profile_completed": True,
        "household_type": "Working couple",
        "home_type": "2-3BHK Apartment",
        "city": "Bengaluru",
        "season": "Monsoon / Humidity",
        "daily_maid": "Yes (daily sweeping, mopping, dishes)",
        "home_custom_note": "Working couple; multiple appliance brands; turned OFF generic coupon notifications.",
        "appliances": ["RO Purifier", "AC", "Geyser", "Washing Machine", "Painted Interior Walls"],
        "appliance_custom_note": "Small peeling putty patch near balcony wall after rain.",
        "update_pref": "Home-matched upkeep alerts (RO / AC / seasonal, zero coupon spam)",
        "update_custom_note": "Only relevant booking & home upkeep alerts, never discount blasts.",
        "past_bookings": [
            {
                "category": "Cleaning & Pest Control",
                "service": "Bathroom & Deep Clean",
                "days_ago": 20,
                "included_note": "Machine deep clean with professional chemicals.",
                "excluded_note": "Wall touch-ups excluded.",
                "pro_note": "Trained pro; liked cleaning chemicals.",
            },
            {
                "category": "AC & Appliance Repair",
                "service": "Water Purifier (RO) Service",
                "days_ago": 40,
                "included_note": "Filter check & TDS test.",
                "excluded_note": "Replacement candles billed separately.",
                "pro_note": "Smooth visit.",
            },
        ],
        "pending_chores": ["Peeling wall putty near balcony door"],
    },
}

# Additive test persona for Package Memory (does not modify existing personas)
DEMO_PERSONAS[pm.SNEHA_PACKAGE_TEST_KEY] = pm.get_sneha_test_persona()

# Native Gemini Function Declarations (5 distinct customer-side tools)
GEMINI_TOOLS = [
    {
        "functionDeclarations": [
            {
                "name": "ask_clarifying_followup",
                "description": (
                    "INTELLIGENT CLARIFICATION TOOL. Choose this tool on the FIRST turn when the user asks "
                    "whether a service makes sense (e.g., AC/RO/appliance check, repair, or home upkeep) OR "
                    "mentions owning an appliance (e.g., '3-year-old water purifier'), AND critical decision facts "
                    "are missing from their profile (such as when it was last serviced, current symptoms/issues, "
                    "or whether guests/events are coming up). Ask ONLY 2 short, practical questions with 3-4 quick-tap "
                    "answer options each so the user can reply in 5 seconds instead of you guessing blindly. "
                    "NEVER call this tool if the user ALREADY answered your follow-up questions in this thread."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "headline": {"type": "STRING", "description": "Short friendly 1-line intro like '2 quick checks so I do not guess blindly'"},
                        "why_asking": {"type": "STRING", "description": "1 short sentence explaining why these 2 details decide whether to book or skip."},
                        "questions": {
                            "type": "ARRAY",
                            "items": {
                                "type": "OBJECT",
                                "properties": {
                                    "question": {"type": "STRING", "description": "Short plain-English question (e.g., 'When was your RO purifier last serviced?')"},
                                    "options": {"type": "ARRAY", "items": {"type": "STRING"}, "description": "3 to 4 crisp tap-able choices (UI automatically adds an Other/Custom input)."},
                                },
                                "required": ["question", "options"],
                            },
                            "description": "Exactly 2 short high-value questions (never more than 3).",
                        },
                        "context_signals_used": {"type": "ARRAY", "items": {"type": "STRING"}},
                    },
                    "required": ["headline", "why_asking", "questions", "context_signals_used"],
                },
            },
            {
                "name": "advise_no_booking_needed",
                "description": (
                    "HONESTY / NON-NUDGE GUARDRAIL TOOL. Choose this tool whenever the customer does NOT "
                    "need to book a Urban Company service right now: e.g., (a) they already serviced that "
                    "category recently (<60 days), (b) their daily maid covers routine cleaning, "
                    "(c) the issue is a quick safe 2-minute DIY check first, OR (d) it is a single tiny "
                    "low-cost chore (like 1 dripping tap or 1 loose switch) that isn't worth a standalone "
                    "booking fee and should be saved to their Pending Home Chores list until 2–3 tasks accumulate."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "headline": {"type": "STRING", "description": "Short clear headline like 'Skip booking right now' or 'Save this tiny fix to club later'"},
                        "verdict_type": {"type": "STRING", "enum": ["SKIP_NOT_NEEDED", "TRY_DIY_FIRST", "SAVE_TO_CLUB_LATER"]},
                        "plain_explanation": {"type": "STRING", "description": "2-3 crisp layman sentences explaining WHY not to book right now, referencing their exact home setup or recent booking date."},
                        "diy_or_next_step": {"type": "STRING", "description": "Concrete safe 2-minute check OR exact advice on when it becomes worth booking."},
                        "suggested_chore_to_save": {"type": "STRING", "description": "Optional short label (3-6 words) to add to their Pending Home Chores list, or empty string if nothing to save."},
                        "context_signals_used": {"type": "ARRAY", "items": {"type": "STRING"}, "description": "List of 2-4 exact home-profile or booking-history facts used."},
                    },
                    "required": ["headline", "verdict_type", "plain_explanation", "diy_or_next_step", "context_signals_used"],
                },
            },
            {
                "name": "plan_smart_clubbing",
                "description": (
                    "Choose this tool ONLY when multiple tasks genuinely belong together: EITHER (A) SAME-SPECIALIST "
                    "1-visit clubbing (e.g., Cleaning crew: living room deep clean + sofa shampooing + fan degreasing; "
                    "Handyman: dripping tap + loose switch + door hinge; Appliance tech: 2 ACs or RO + geyser check), "
                    "OR (B) a genuine causal/occasion sequence (e.g., Kitchen Deep Clean BEFORE Kitchen Pest Control, "
                    "or Plumbing Seal Check BEFORE Wall Painting touch-up). NEVER club unrelated trades into 'one visit' "
                    "(e.g., NEVER club an RO purifier tech with sofa shampooing or fan dusting!). If only ONE clear "
                    "service is needed (like an RO red-light filter change), use `recommend_cross_category_next` with "
                    "that 1 focused service instead of forcing random clubbing."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "headline": {"type": "STRING", "description": "Short clear clubbing headline"},
                        "clubbing_rationale": {
                            "type": "STRING",
                            "description": "Explicitly explain WHY these tasks pair together: e.g., 'Same-specialist 1-visit club (saves visit overhead)' or 'Logical sequence (separate specialists: do A before B)'.",
                        },
                        "recommended_club_items": {
                            "type": "ARRAY",
                            "items": {
                                "type": "OBJECT",
                                "properties": {
                                    "category": {"type": "STRING"},
                                    "service_name": {"type": "STRING"},
                                    "why_it_fits_your_home": {"type": "STRING"},
                                    "usually_included": {"type": "STRING"},
                                    "usually_extra": {"type": "STRING"},
                                },
                                "required": ["category", "service_name", "why_it_fits_your_home", "usually_included", "usually_extra"],
                            },
                            "description": "1 to 2 genuinely related tasks with a real trade or causal link.",
                        },
                        "intentionally_skipped": {"type": "STRING", "description": "What you deliberately did NOT suggest (ONLY cite facts actually present in HOME PROFILE; if daily maid is 'Not shared yet', NEVER mention a daily maid!)."},
                        "before_pro_arrives_tip": {"type": "STRING", "description": "1 practical scope/preparation check so there are zero on-site surprises."},
                        "context_signals_used": {"type": "ARRAY", "items": {"type": "STRING"}},
                    },
                    "required": ["headline", "clubbing_rationale", "recommended_club_items", "intentionally_skipped", "before_pro_arrives_tip", "context_signals_used"],
                },
            },
            {
                "name": "recommend_cross_category_next",
                "description": (
                    "Choose this tool when the customer asks what else their home might genuinely need between "
                    "bookings (Days 15-90) or asks about scope/inclusions for a repeat booking, AND there IS a real "
                    "unmet gap based on their appliances, season, and past bookings (NOT covered by daily maid or "
                    "recently serviced). Recommend at most 2 services. Zero discounts or coupons."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "headline": {"type": "STRING"},
                        "recommendations": {
                            "type": "ARRAY",
                            "items": {
                                "type": "OBJECT",
                                "properties": {
                                    "category": {"type": "STRING"},
                                    "service_name": {"type": "STRING"},
                                    "why_now": {"type": "STRING"},
                                    "usually_included": {"type": "STRING"},
                                    "usually_extra": {"type": "STRING"},
                                },
                                "required": ["category", "service_name", "why_now", "usually_included", "usually_extra"],
                            },
                        },
                        "intentionally_skipped": {"type": "STRING", "description": "Categories skipped because of recent service or daily maid."},
                        "context_signals_used": {"type": "ARRAY", "items": {"type": "STRING"}},
                    },
                    "required": ["headline", "recommendations", "intentionally_skipped", "context_signals_used"],
                },
            },
            {
                "name": "identify_issue_from_photo",
                "description": (
                    "Choose this tool when the user uploads a photo of a home issue (e.g., peeling wall paint/putty, "
                    "damp patch, leaky tap, greasy chimney, dusty AC, electrical switch) and needs to know what it "
                    "looks like, which exact Urban Company core category handles it, safe DIY check first, "
                    "what is usually included vs extra, and whether to book standalone, club, or skip."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "headline": {"type": "STRING"},
                        "what_photo_shows": {"type": "STRING", "description": "Plain-English description of what is visible in the photo (never fabricate details not visible)."},
                        "matched_uc_category": {"type": "STRING", "description": "One of the 6 core UC categories (never InstaHelp), or 'DIY / No Service Needed'."},
                        "matched_service": {"type": "STRING"},
                        "book_club_or_skip": {"type": "STRING", "enum": ["BOOK_STANDALONE", "CLUB_WITH_OTHER_TASKS", "TRY_DIY_OR_SKIP"]},
                        "safe_quick_check_first": {"type": "STRING", "description": "1-2 safe checks before paying an inspection fee."},
                        "usually_included": {"type": "STRING"},
                        "usually_extra_to_confirm": {"type": "STRING", "description": "Exact exclusions/add-ons to ask upfront before approving work."},
                        "smart_clubbing_idea": {"type": "STRING", "description": "Optional related task from their home profile/pending chores that pairs well, or 'None needed'."},
                        "context_signals_used": {"type": "ARRAY", "items": {"type": "STRING"}},
                    },
                    "required": [
                        "headline",
                        "what_photo_shows",
                        "matched_uc_category",
                        "matched_service",
                        "book_club_or_skip",
                        "safe_quick_check_first",
                        "usually_included",
                        "usually_extra_to_confirm",
                        "smart_clubbing_idea",
                        "context_signals_used",
                    ],
                },
            },
        ]
    }
]

SYSTEM_PROMPT = """You are UC HomePulse AI, an honest, pull-based, customer-side Home Service Helper prototype for Indian households (built as an independent PM discovery prototype, no affiliation with Urban Company).

STRICT RULES (NEVER VIOLATE):
1. ALWAYS call exactly ONE of the 5 provided tools. Never reply with plain unstructured text.
2. NEVER mention or suggest discounts, coupons, promo codes, memberships, subscriptions, cashback, or price cuts.
3. NEVER mention or suggest InstaHelp (excluded from scope).
4. NEVER claim to book a service, call a technician, or access the user's real Urban Company account.
5. NEVER INVENT UNSTATED HOME FACTS: Check HOME PROFILE carefully. If Daily Maid is "Not shared yet", NEVER mention a daily maid! If Pending Chores is "None", NEVER invent dusty fans or sofa stains! ONLY cite facts explicitly present in HOME PROFILE, PAST BOOKINGS, USER REQUEST, or FOLLOW-UP ANSWERS.
6. STRICT REAL-WORLD CLUBBING RATIONALE:
   - NEVER club unrelated trades into "one technician visit" (for example, an RO water purifier technician CANNOT do sofa shampooing or fan dusting!).
   - Valid clubbing follows 3 clear real-world rationales (and you must state WHICH rationale applies):
     (A) Same-Trade 1-Visit Club: Same specialist handles 2+ tasks in one visit (Cleaning crew: deep clean + sofa + fans; Handyman: tap + switch + hinge; Appliance tech: RO + geyser/AC/washing machine).
     (B) Same-Room / Water-Zone Pair (Separate Specialists, Same Weekend): e.g., RO Purifier sits in the kitchen water line, so if the user ALSO owns a kitchen chimney or has an under-sink leak/pest issue, pairing kitchen-zone upkeep on the same blocked weekend morning makes sense (clearly note separate specialist).
     (C) Causal Sequence: Kitchen Clean BEFORE Pest Control gel; Plumbing seal check BEFORE Wall Painting touch-up.
   - If the user has ONE clear standalone need (like an RO red light on a blank profile with no other owned appliances listed), recommend ONLY that 1 focused service using `recommend_cross_category_next` instead of forcing irrelevant extras!
7. BE INTELLIGENT — ASK BEFORE GUESSING: If key facts like "when was it last serviced?" or "any symptoms?" are missing and no FOLLOW-UP ANSWERS exist yet, call `ask_clarifying_followup` (max 2 short questions with quick-tap choices). Once FOLLOW-UP ANSWERS exist, NEVER call `ask_clarifying_followup` again — give a final decisive verdict!
8. HONEST RESTRAINT FIRST: If the appliance was serviced recently and works fine, or the user recently booked that category (<60 days), or it's a single tiny low-ticket fix better saved for later, call `advise_no_booking_needed`.
9. Use crisp, warm, everyday Indian English — zero corporate jargon, no em-dashes, short scannable sentences.
10. If an image is attached, ALWAYS inspect what is genuinely visible and call `identify_issue_from_photo`.
"""


def get_api_key(st_secrets: Any = None) -> str:
    if st_secrets is not None:
        try:
            v = st_secrets.get("GEMINI_API_KEY", "")
            if v:
                return str(v).strip()
        except Exception:
            pass
    return os.getenv("GEMINI_API_KEY", "").strip()


def format_home_context(state: dict[str, Any]) -> str:
    bookings_lines = []
    for b in state.get("past_bookings", []):
        bookings_lines.append(
            f"- {b['category']} ({b['service']}), {b['days_ago']} days ago | "
            f"Included: {b.get('included_note', 'n/a')} | Excluded: {b.get('excluded_note', 'n/a')} | "
            f"Pro note: {b.get('pro_note', 'n/a')}"
        )
    chores = state.get("pending_chores", [])
    return (
        f"HOME PROFILE:\n"
        f"- Household Type: {state.get('household_type', 'Not shared yet')} | Home Size: {state.get('home_type')} | City: {state.get('city')} | Season/Context: {state.get('season')}\n"
        f"- Daily Maid: {state.get('daily_maid')}\n"
        f"- Custom Home Note: {state.get('home_custom_note') or 'None'}\n"
        f"- Key Appliances & Surfaces: {', '.join(state.get('appliances', [])) or 'None specified'}\n"
        f"- Custom Appliance/Surface Note: {state.get('appliance_custom_note') or 'None'}\n"
        f"- Update Preference: {state.get('update_pref')} ({state.get('update_custom_note') or 'no extra note'})\n\n"
        f"PAST BOOKINGS:\n" + ("\n".join(bookings_lines) if bookings_lines else "- None logged yet") + "\n\n"
        f"PENDING SMALL CHORES LIST:\n" + (", ".join(chores) if chores else "None")
        + pm.format_packages_for_ai(state.get("packages"))
    )


def _fallback_response(
    user_message: str,
    state: dict[str, Any],
    has_image: bool,
    reason: str,
    followup_qa: list[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """Deterministic safety net if API key is missing or rate-limited. Never invents unstated service history."""
    if not has_image and not followup_qa and state.get("packages"):
        pkg_fb = pm.package_fallback_response(user_message, state, reason)
        if pkg_fb is not None:
            return pkg_fb

    msg = user_message.lower()
    ans_only = " ".join(a for _, a in (followup_qa or [])).lower()
    has_maid = "yes" in str(state.get("daily_maid", "")).lower()
    recent_clean = any(
        b.get("category") == "Cleaning & Pest Control" and int(b.get("days_ago", 999)) <= 45
        for b in state.get("past_bookings", [])
    )

    if followup_qa:
        is_recent = any(w in ans_only for w in ("within the last 3", "1–3", "1-3", "2 months", "3 months", "last month", "recently"))
        is_overdue = any(w in ans_only for w in ("over a year", "never", "6–12", "6-12", "more than", "not sure", "1 year", "long time"))
        has_symptom = any(w in ans_only for w in ("weak", "noise", "leak", "smell", "taste", "red light", "slow", "not cooling", "dust", "issue", "problem", "bad"))
        works_fine = any(w in ans_only for w in ("working fine", "completely fine", "no issue", "no symptoms"))

        if has_symptom or (is_overdue and not is_recent):
            is_ro = any(w in msg for w in ("ro", "purifier", "water"))
            is_ac = any(w in msg for w in ("ac", "air conditioner", "cooling"))
            if is_ro and not is_ac:
                svc_name = "RO Water Purifier Service & Filter Check"
                inc = "Pre-filter, sediment/carbon filter check, TDS test, and tank sanitization."
                exc = "RO membrane or booster pump replacement if damaged (confirm quote before approving)."
            elif is_ac:
                svc_name = "AC Foam-Jet Service & Filter Clean"
                inc = "Indoor/outdoor coil foam-jet wash, filter cleaning, drain line flush, and cooling check."
                exc = "Gas top-up (only after verified leak test) or capacitor/PCB spare parts."
            else:
                svc_name = "Appliance Preventive Check-Up"
                inc = "Full diagnostic inspection, basic cleaning, and airflow/drain check."
                exc = "Spare parts or component replacement billed only after your upfront approval."

            why_txt = (
                "Based on the symptoms you shared, a preventive inspection now prevents bigger breakdown costs."
                if has_symptom
                else "Since it has been a while (or you are unsure when it was last serviced), a preventive clean keeps efficiency up and avoids surprise issues."
            )
            return {
                "tool": "recommend_cross_category_next",
                "args": {
                    "headline": f"Yes, a preventive {svc_name} makes sense",
                    "recommendations": [
                        {
                            "category": "AC & Appliance Repair",
                            "service_name": svc_name,
                            "why_now": why_txt,
                            "usually_included": inc,
                            "usually_extra": exc,
                        }
                    ],
                    "intentionally_skipped": "Focused only on the specific appliance you asked about; skipped unrelated cleaning or handyman add-ons.",
                    "context_signals_used": [f"Follow-up answers: {ans_only[:90]}"],
                },
                "model_used": f"fallback ({reason})",
                "latency_ms": 0,
            }

        if is_recent and works_fine:
            return {
                "tool": "advise_no_booking_needed",
                "args": {
                    "headline": "Skip booking right now, it was recently serviced and works fine",
                    "verdict_type": "SKIP_NOT_NEEDED",
                    "plain_explanation": (
                        "You confirmed it was serviced recently and is working fine with no symptoms, "
                        "so there is no need to spend on another visit right now."
                    ),
                    "diy_or_next_step": "Check back after 6 months or if cooling/water quality noticeably drops.",
                    "suggested_chore_to_save": "",
                    "context_signals_used": [f"Follow-up answers: {ans_only[:90]}"],
                },
                "model_used": f"fallback ({reason})",
                "latency_ms": 0,
            }

        # Works fine, without claiming it was recently serviced!
        return {
            "tool": "advise_no_booking_needed",
            "args": {
                "headline": "No urgent service needed today since it is working fine",
                "verdict_type": "SKIP_NOT_NEEDED",
                "plain_explanation": (
                    "Since you mentioned it is working fine with no current issues, there is no urgent need to book today. "
                    "Only consider a preventive filter clean ahead of peak summer if it has been over 6 months since your last service."
                ),
                "diy_or_next_step": "Keep an eye on airflow, smell, or unusual noise and check back before peak summer.",
                "suggested_chore_to_save": "",
                "context_signals_used": [f"Follow-up answers: {ans_only[:90]}"],
            },
            "model_used": f"fallback ({reason})",
            "latency_ms": 0,
        }

    if not followup_qa and not has_image and any(w in msg for w in ("purifier", "ro ", "ac ", "appliance", "geyser", "washing machine")):
        return {
            "tool": "ask_clarifying_followup",
            "args": {
                "headline": "2 quick checks so I don't guess blindly",
                "why_asking": "Knowing when your appliance was last serviced and whether it shows any issues helps decide whether to book or skip.",
                "questions": [
                    {
                        "question": "When was your appliance / water purifier last serviced?",
                        "options": ["Within the last 3–6 months", "6–12 months ago", "Over a year ago / Never", "Not sure"],
                    },
                    {
                        "question": "Are you noticing any early issues right now?",
                        "options": ["Working completely fine", "Weak cooling or slight taste/flow change", "Making noise or leaking"],
                    },
                ],
                "context_signals_used": [state.get("home_type", "Home"), "Last service date missing"],
            },
            "model_used": f"fallback ({reason})",
            "latency_ms": 0,
        }

    if has_image:
        return {
            "tool": "advise_no_booking_needed",
            "args": {
                "headline": "Live photo check temporarily unavailable — please retry or describe it",
                "verdict_type": "TRY_DIY_FIRST",
                "plain_explanation": (
                    "Live Gemini Vision could not inspect your photo right now (" + reason + "), "
                    "so HomePulse AI refuses to guess what is in the image."
                ),
                "diy_or_next_step": "Tap 'Inspect Photo' again in a few seconds, or switch to 'Ask / Plan Service' and describe the issue in 1 sentence.",
                "suggested_chore_to_save": "",
                "context_signals_used": ["Live vision unavailable — refused to guess"],
            },
            "model_used": f"fallback ({reason})",
            "latency_ms": 0,
        }

    if any(w in msg for w in ("one tap", "dripping", "single", "just one", "loose switch", "small fix", "plumbing", "tap")):
        handyman_chores = [
            c for c in state.get("pending_chores", [])
            if any(k in c.lower() for k in ("tap", "pipe", "switch", "leak", "hinge", "door", "wiring", "socket", "flush", "sink", "plumb", "electr"))
        ]
        if len(handyman_chores) >= 2:
            return {
                "tool": "plan_smart_clubbing",
                "args": {
                    "headline": "Club your pending plumbing/electrical fixes into one visit",
                    "clubbing_rationale": "Same-specialist handyman visit: combining 2+ small plumbing/electrical fixes avoids paying standalone visit overhead for one tiny tap.",
                    "recommended_club_items": [
                        {
                            "category": "Electrician, Plumber & Carpenter",
                            "service_name": "Bundled Small Fixes (" + ", ".join(handyman_chores[:2]) + ")",
                            "why_it_fits_your_home": "Matches the small handyman chores you already saved, handled in one visit.",
                            "usually_included": "Diagnosis, tightening, washer change, and standard labor for booked items.",
                            "usually_extra": "Spare parts, branded valves, or additional fixtures added on-site.",
                        }
                    ],
                    "intentionally_skipped": "Skipped cleaning and appliance categories since they require different specialists.",
                    "before_pro_arrives_tip": "List every minor fixture upfront so the technician brings basic washers/screws and quotes parts clearly before replacing.",
                    "context_signals_used": [f"Matching handyman chores: {len(handyman_chores)}"],
                },
                "model_used": f"fallback ({reason})",
                "latency_ms": 0,
            }
        return {
            "tool": "advise_no_booking_needed",
            "args": {
                "headline": "Hold off on booking UC just for one tiny fix",
                "verdict_type": "SAVE_TO_CLUB_LATER",
                "plain_explanation": (
                    "For a single small job like one dripping tap, booking a standalone visit often isn't worth "
                    "the platform and visit overhead. Save it to your Pending Chores list until 2 to 3 small handyman tasks add up."
                ),
                "diy_or_next_step": "Check if the tap aerator or handle screw is just loose. Once another small plumbing or electrical chore comes up, club them in one visit.",
                "suggested_chore_to_save": "Dripping kitchen tap fix",
                "context_signals_used": ["Single small plumbing/handyman job", "Zero unrelated cleaning pushed"],
            },
            "model_used": f"fallback ({reason})",
            "latency_ms": 0,
        }

    if any(w in msg for w in ("do i need", "anything else", "30 days", "recently")) and recent_clean:
        return {
            "tool": "advise_no_booking_needed",
            "args": {
                "headline": "Skip booking right now, your home is already covered",
                "verdict_type": "SKIP_NOT_NEEDED",
                "plain_explanation": (
                    "Your last Home Cleaning was within the past 45 days"
                    + (" and your daily maid already handles routine upkeep." if has_maid else ".")
                    + " There is no urgent reason to spend on another cleaning visit right now."
                ),
                "diy_or_next_step": "Check back in 2 to 3 months or before summer/festivals if your AC or kitchen chimney needs attention.",
                "suggested_chore_to_save": "",
                "context_signals_used": ["Recent Home Cleaning (<45d)", state.get("daily_maid", "")],
            },
            "model_used": f"fallback ({reason})",
            "latency_ms": 0,
        }

    return {
        "tool": "plan_smart_clubbing",
        "args": {
            "headline": "Smart tasks to club with your upcoming visit",
            "clubbing_rationale": "Same-specialist cleaning visit: combining machine-based deep tasks in one visit saves repeat setup overhead.",
            "recommended_club_items": [
                {
                    "category": "Cleaning & Pest Control",
                    "service_name": "Sofa / Upholstery Shampooing or Fan Degreasing",
                    "why_it_fits_your_home": "Same heavy-equipment cleaning crew can finish fabric extraction and high-reach fans in the same slot.",
                    "usually_included": "Machine vacuuming, foam scrubbing, and wet extraction on booked seats/fans.",
                    "usually_extra": "Cushion covers inside wash, balcony grill scrubbing, or cabinet interiors.",
                },
            ],
            "intentionally_skipped": "Skipped unrelated appliance or plumbing trades so we never mix different specialists into one fake visit.",
            "before_pro_arrives_tip": "Confirm upfront whether interior cabinets or heavy chimney dismantling are needed so there are no on-site add-on surprises.",
            "context_signals_used": [state.get("home_type", "Home"), state.get("season", "Current season")],
        },
        "model_used": f"fallback ({reason})",
        "latency_ms": 0,
    }


def run_homepulse_agent(
    user_message: str,
    state: dict[str, Any],
    api_key: str,
    image_bytes: bytes | None = None,
    image_mime: str | None = None,
    followup_qa: list[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """Call Gemini with native tool calling (+ optional Vision photo + follow-up Q&A) and return structured result."""
    if not api_key:
        return _fallback_response(user_message, state, bool(image_bytes), "GEMINI_API_KEY not set", followup_qa)

    ctx = format_home_context(state)
    qa_block = ""
    if followup_qa:
        lines = [f"- Q: {q}\n  User Answer: {a}" for q, a in followup_qa]
        qa_block = (
            "\n\nFOLLOW-UP ANSWERS ALREADY PROVIDED BY USER (DO NOT call ask_clarifying_followup again — give a final verdict now!):\n"
            + "\n".join(lines)
        )

    parts: list[dict[str, Any]] = [
        {
            "text": (
                f"{ctx}\n\n"
                f"USER REQUEST:\n{user_message.strip()}"
                f"{qa_block}\n\n"
                "Choose the single most helpful tool. Remember: NEVER suggest discounts/coupons or InstaHelp. "
                "If key details like last-service timing or symptoms are missing and no follow-up answers exist yet, "
                "call `ask_clarifying_followup` (max 2 short questions). Otherwise give a final decisive verdict and "
                "honestly call `advise_no_booking_needed` if no booking is warranted right now."
            )
        }
    ]
    if image_bytes and image_mime:
        parts.append(
            {
                "inlineData": {
                    "mimeType": image_mime,
                    "data": base64.b64encode(image_bytes).decode("ascii"),
                }
            }
        )

    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": parts}],
        "tools": GEMINI_TOOLS,
        "toolConfig": {"functionCallingConfig": {"mode": "ANY"}},
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 1000},
    }

    t0 = time.time()
    last_err = ""
    # Use fastest active Gemini 3.5 / 3.x Flash models with brief retry on transient 503
    for model_name in ("gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3-flash-preview", "gemini-flash-lite-latest"):
        for attempt in range(2):
            try:
                resp = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent",
                    headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
                    json=payload,
                    timeout=20,
                )
                if resp.status_code in (429, 503) and attempt == 0:
                    last_err = f"{model_name} HTTP {resp.status_code}"
                    time.sleep(0.8)
                    continue
                if resp.status_code in (404, 429, 503):
                    last_err = f"{model_name} HTTP {resp.status_code}"
                    break
                resp.raise_for_status()
                data = resp.json()
                cands = data.get("candidates") or []
                if not cands:
                    last_err = f"{model_name} empty candidates"
                    break
                out_parts = (cands[0].get("content") or {}).get("parts") or []
                for p in out_parts:
                    fc = p.get("functionCall")
                    if fc and fc.get("name"):
                        return pm.enrich_package_ai_response(
                            user_message,
                            state,
                            {
                                "tool": fc["name"],
                                "args": fc.get("args") or {},
                                "model_used": model_name,
                                "latency_ms": int((time.time() - t0) * 1000),
                            },
                        )
                last_err = f"{model_name} returned no functionCall"
                break
            except Exception as exc:
                last_err = f"{model_name}: {str(exc)[:100]}"
                break

    return _fallback_response(user_message, state, bool(image_bytes), last_err or "API error", followup_qa)


def get_contextual_service_tip(category: str, state: dict[str, Any]) -> dict[str, Any]:
    """Instant, zero-latency contextual preview when user clicks/hovers a service on the UC Home screen."""
    if category not in CORE_CATEGORIES:
        category = next(iter(CORE_CATEGORIES.keys()))
    info = CORE_CATEGORIES[category]

    # On a blank home profile, NEVER make personalized recommendations — show public scope info only!
    if not state.get("profile_completed"):
        return {
            "badge": "Public Scope Guide · Set Up Home to Personalize",
            "badge_tone": "info",
            "message": (
                f"You haven't shared your household setup yet, so HomePulse AI won't guess what your home needs. "
                f"Typical {category} scope includes: {info['usually_included'][0]}."
            ),
            "club_idea": f"Common exclusion to verify before booking: {info['usually_extra'][0]}.",
            "suggested_prompt": f"I'm looking at {category}. Ask me 2 quick questions about my home so you can tell me whether I need this right now or should skip.",
        }

    has_maid = any(w in str(state.get("daily_maid", "")).lower() for w in ("yes", "part-time", "weekly"))
    appliances = set(state.get("appliances", []))
    past = state.get("past_bookings", [])
    recent_same = [b for b in past if b.get("category") == category and int(b.get("days_ago", 999)) <= 45]
    older_same = [b for b in past if b.get("category") == category and int(b.get("days_ago", 999)) > 45]

    if recent_same:
        days = recent_same[0]["days_ago"]
        return {
            "badge": "Honest Restraint: Recently Done",
            "badge_tone": "skip",
            "message": (
                f"You already completed {recent_same[0]['service']} just {days} days ago. "
                f"Unless something specific came up, you probably don't need to rebook {category} yet."
            ),
            "club_idea": (
                "If another home gap came up instead (like AC/RO or small repairs), ask HomePulse AI before booking."
            ),
            "suggested_prompt": f"I completed {recent_same[0]['service']} {days} days ago. Do I actually need anything in {category} right now, or should I skip?",
        }

    if category == "Cleaning & Pest Control":
        if not state.get("profile_completed"):
            maid_note = "Tell us your home size and whether you have a daily maid so we only suggest deep-clean tasks you actually need."
        elif has_maid:
            maid_note = "Since you have a daily maid, skip basic sweeping/mopping and focus only on machine-level deep tasks (Bathroom & Kitchen, Sofa, or Full Home)."
        else:
            maid_note = "Since you don't have a daily maid, a bundled Bathroom & Kitchen or Full Home Deep Clean saves the most effort."
        pair_hint = (
            "Sofa Shampooing or Fan Degreasing (same cleaning crew)"
            if not ("Kitchen Chimney" in appliances)
            else "Sofa Shampooing or Kitchen Chimney Degreasing"
        )
        past_note = f" (Your last clean was {older_same[0]['days_ago']} days ago.)" if older_same else ""
        return {
            "badge": "Personalized for Your Home" if state.get("profile_completed") else "Set Up Home for Tailored Advice",
            "badge_tone": "club",
            "message": f"{maid_note}{past_note} Best same-visit clubbing option: <strong>{pair_hint}</strong>.",
            "club_idea": f"Watch out for common exclusions before booking: {info['usually_extra'][0]}.",
            "suggested_prompt": f"I'm planning {category} soon. Based on my home setup and past bookings, what related tasks make sense to club in the same visit, and what should I skip?",
        }

    if category == "Electrician, Plumber & Carpenter":
        chores = state.get("pending_chores", [])
        if chores:
            return {
                "badge": f"Club Your {len(chores)} Pending Chore(s)",
                "badge_tone": "club",
                "message": f"You already saved: <strong>{', '.join(chores[:2])}</strong>. Combine 2–3 small fixes in one visit so standalone visit overhead makes sense.",
                "club_idea": "Always confirm spare-part costs separately before approving on-site replacements.",
                "suggested_prompt": f"I have these pending chores: {', '.join(chores)}. Should I book Electrician, Plumber & Carpenter now or wait to club more tasks?",
            }
        return {
            "badge": "Small-Job Restraint Check",
            "badge_tone": "info",
            "message": "For just 1 tiny fix (like a dripping tap), it often isn't worth a standalone booking. Club 2–3 small repairs into one visit, or snap a photo first!",
            "club_idea": "Use HomePulse AI to run a 2-minute check before paying an inspection fee.",
            "suggested_prompt": "Just one kitchen tap is dripping slowly. Is it worth booking Urban Company right now?",
        }

    if category in ("Painting & Upgrade", "Wall Makeover"):
        return {
            "badge": "Snap a Photo First",
            "badge_tone": "photo",
            "message": "Not sure if peeling paint or wall putty needs Painting & Upgrade or a Wall Makeover? Snap a photo in HomePulse AI to match the exact bucket first.",
            "club_idea": f"Key exclusion to check upfront: {info['usually_extra'][0]}.",
            "suggested_prompt": "A small patch of wall paint and putty is peeling near my balcony. Should I pick Painting & Upgrade or Wall Makeover, and what should I check before booking?",
        }

    return {
        "badge": "Tailored Scope Preview",
        "badge_tone": "info",
        "message": f"Typical cycle: ~{info['typical_cycle_days']} days. Key pair for your home: {info['common_clubbing_pairs'][0]}.",
        "club_idea": f"Common exclusion to verify upfront: {info['usually_extra'][0]}.",
        "suggested_prompt": f"Based on my home profile and past bookings, does {category} make sense for my home right now, and what is usually included vs extra?",
    }


def build_smart_reentry_nudge(state: dict[str, Any]) -> dict[str, str]:
    """Generate a concrete, zero-coupon Day-45 smart notification preview showing how UC brings users back in 90d."""
    hh = state.get("household_type", "Your household")
    apps = state.get("appliances") or []
    pref = state.get("update_pref", "")
    season = state.get("season", "this season")
    past_cats = {b.get("category") for b in state.get("past_bookings", [])}

    if "RO Purifier" in apps and "AC & Appliance Repair" not in past_cats:
        title = "Quick check on your RO Purifier? (Zero coupons)"
        body = (
            f"Hi! For a {hh.lower()} using an RO purifier, filters usually need a quick check every 6 to 9 months. "
            "Tap HomePulse AI for 2 quick questions to see if yours is actually due or fine to skip."
        )
        prompt = "I got a home-matched reminder about my RO purifier. Do I actually need to service or change filters right now?"
    elif "AC" in apps and "AC & Appliance Repair" not in past_cats:
        title = f"AC filter check ahead of {season.lower()}?"
        body = (
            f"Based on your {state.get('home_type', 'home')} setup ({hh}), an AC foam-jet check prevents weak cooling. "
            "Tap to check in 10 seconds whether your ACs need service or can wait."
        )
        prompt = "I got a reminder about my AC. Based on my home profile, does AC servicing make sense right now or should I skip?"
    elif "Kitchen Chimney" in apps:
        title = "Kitchen chimney & deep-clean clubbing check"
        body = (
            f"For a {hh.lower()} with a kitchen chimney, degreasing pairs cleanly in the same kitchen zone. "
            "Tap HomePulse AI to check if it's due or better skipped."
        )
        prompt = "I own a kitchen chimney. Does kitchen chimney degreasing make sense right now, or can I club it with something else?"
    else:
        title = "Quiet 45-day HomePulse check-in (Zero spam)"
        body = (
            f"Tailored to your {state.get('home_type', 'home')} ({hh}) · Preference: {pref}. "
            "Have 2–3 small home chores piling up? Tap to see if they are worth clubbing into one visit."
        )
        prompt = "Based on my household profile and past bookings, is there anything genuinely worth checking in my home right now, or should I skip?"

    return {"title": title, "body": body, "prompt": prompt}
