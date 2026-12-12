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
        "profile_source": "blank",
        "profile_completed": False,
        "household_type": "Not shared yet",
        "home_type": "Not shared yet",
        "city": "Not shared yet",
        "season": "Not shared yet",
        "daily_maid": "Not shared yet",
        "home_custom_note": "",
        "appliances": [],
        "appliance_custom_note": "",
        "update_pref": "Not shared yet",
        "update_custom_note": "",
        "past_bookings": [],
        "pending_chores": [],
    },
    "Demo A: Lapsed Cleaning (2BHK · 110d ago)": {
        "label": "Demo A: Lapsed · Home Cleaning 110d ago",
        "profile_source": "demo",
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
        "profile_source": "demo",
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
        "profile_source": "demo",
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
DEMO_PERSONAS[pm.SNEHA_PACKAGE_TEST_KEY] = {**pm.get_sneha_test_persona(), "profile_source": "demo"}

# Native Gemini Function Declarations (5 distinct customer-side tools)
GEMINI_TOOLS = [
    {
        "functionDeclarations": [
            {
                "name": "ask_clarifying_followup",
                "description": (
                    "INTELLIGENT CLARIFICATION & DISCOVERY TOOL. Choose this tool on the FIRST turn when: "
                    "(A) The user has ONE small non-urgent chore (e.g., a loose/slowly dripping kitchen tap, one loose switch, "
                    "one squeaky hinge, or 1 saved pending chore) and you should ask 3 to 4 lightweight, STRICTLY SAME-TRADE discovery "
                    "questions to uncover other genuine compatible household needs that the SAME professional could handle in one visit "
                    "(e.g., for a plumbing tap, ask ONLY plumbing questions — taps, flush valves, sink drains, pipes — NEVER ask about "
                    "electrical switches or carpentry; always include clear 'No / None right now' options and never pressure or invent problems); OR "
                    "(B) The user asks whether a service makes sense (e.g., AC/RO/appliance check, cleaning, or home upkeep) "
                    "AND critical decision facts are missing from their profile (e.g., blank profile, missing last service date, "
                    "or missing symptoms). Ask 2 to 4 short, practical questions with crisp quick-tap choices. "
                    "NEVER call this tool for URGENT issues (e.g., active heavy leak, burst pipe, sparking switch, broken main lock), "
                    "and NEVER call this tool if the user ALREADY provided follow-up answers in this thread."
                ),
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "headline": {"type": "STRING", "description": "Short friendly 1-line intro like 'A few quick checks to see what fits one visit' or '2 quick checks so I do not guess blindly'"},
                        "why_asking": {"type": "STRING", "description": "1 short sentence explaining why these quick questions help plan one efficient visit or avoid blind guesses."},
                        "questions": {
                            "type": "ARRAY",
                            "items": {
                                "type": "OBJECT",
                                "properties": {
                                    "question": {"type": "STRING", "description": "Short plain-English question"},
                                    "options": {"type": "ARRAY", "items": {"type": "STRING"}, "description": "2 to 4 crisp tap-able choices including a clear 'No / None' option where relevant (UI automatically adds an Other/Custom input)."},
                                },
                                "required": ["question", "options"],
                            },
                            "description": "2 to 4 short high-value questions (3 to 4 lightweight same-trade discovery questions for a single non-urgent small chore; 2 to 3 when missing appliance/profile facts).",
                        },
                        "context_signals_used": {"type": "ARRAY", "items": {"type": "STRING"}},
                    },
                    "required": ["headline", "why_asking", "questions", "context_signals_used"],
                },
            },
            {
                "name": "advise_no_booking_needed",
                "description": (
                    "HONESTY / NON-NUDGE GUARDRAIL TOOL. Choose this tool whenever the customer genuinely does NOT "
                    "need to book a Urban Company service right now: e.g., (a) they already serviced that category recently (<60 days) "
                    "and it works fine, (b) their confirmed daily maid already covers routine cleaning (ONLY if daily maid is explicitly "
                    "confirmed in HOME PROFILE), (c) the user explicitly chooses not to book right now or is checking an expired/completed "
                    "package, OR (d) the issue is purely a safe 2-minute DIY check with no real repair needed. "
                    "DO NOT use this tool to immediately tell a user with a legitimate single chore (e.g., loose kitchen tap) to wait "
                    "until more problems arise, and DO NOT block a legitimate original service need if discovery finds no extra chores."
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
5. NEVER INVENT UNSTATED HOME FACTS (STRICT BLANK-PROFILE INTEGRITY): Check HOME PROFILE carefully. If Profile Source is "Blank (New User)" or any field says "Not shared yet" / "None specified" / "None logged yet", NEVER assume appliances, city, family details, daily maid availability, previous servicing dates, or maintenance history! ONLY cite facts explicitly present in HOME PROFILE, PAST BOOKINGS, USER REQUEST, or FOLLOW-UP ANSWERS.
6. STRICT REAL-WORLD CLUBBING RATIONALE:
   - NEVER club unrelated trades into "one technician visit" (for example, an RO water purifier technician CANNOT do sofa shampooing or fan dusting!).
   - Valid clubbing follows 3 clear real-world rationales (and you must state WHICH rationale applies):
     (A) Same-Trade 1-Visit Club: Same specialist handles 2+ tasks in one visit (Cleaning crew: deep clean + sofa + fans; Plumber: kitchen tap + bathroom mixer + sink drain/flush; Electrician: loose switch + socket + fan/light; Carpenter: door hinge + drawer channel + lock; Appliance tech: RO + geyser/AC/washing machine).
     (B) Same-Room / Water-Zone Pair (Separate Specialists, Same Weekend): e.g., RO Purifier sits in the kitchen water line, so if the user ALSO owns a kitchen chimney or has an under-sink leak/pest issue, pairing kitchen-zone upkeep on the same blocked weekend morning makes sense (clearly note separate specialist).
     (C) Causal Sequence: Kitchen Clean BEFORE Pest Control gel; Plumbing seal check BEFORE Wall Painting touch-up.
   - If the user has ONE clear standalone need (like an RO red light on a blank profile with no other owned appliances listed, OR a single chore after discovery confirmed no additional tasks), recommend ONLY that 1 focused service using `recommend_cross_category_next` instead of forcing irrelevant extras!
7. DISCOVERY-LED SMART CLUBBING & URGENT FAST-TRACK:
   - URGENT ISSUES: Never delay urgent or safety/disruption needs (e.g., burst or heavily leaking pipe, sparking/burning switch, electrical hazard, overflowing/blocked drain, broken main door lock, completely stopped AC/RO/geyser) for clubbing or extra discovery. Immediately call `recommend_cross_category_next` for the focused urgent service!
   - SINGLE NON-URGENT SMALL CHORE (Turn 1): When the user has ONE small non-urgent chore (e.g., loose/slowly dripping kitchen tap, one loose switch, one loose hinge) and no FOLLOW-UP ANSWERS exist yet, do NOT immediately tell them to wait until more problems arise! Call `ask_clarifying_followup` with 3 to 4 relevant, lightweight discovery questions exploring compatible tasks that the SAME professional could handle (plus a quick urgency check). Keep EVERY discovery question strictly inside the SAME specialist trade: for plumbing (tap/pipe/flush/drain), ask ONLY plumbing questions — NEVER ask about electrical switches/sockets or carpentry; for electrical, ask ONLY electrical questions; for carpentry, ask ONLY carpentry questions. Always give clear "No / None right now" choices; never invent problems or pressure the user.
   - AFTER DISCOVERY ANSWERS (Turn 2): If compatible additional tasks were confirmed, call `plan_smart_clubbing` to combine them into one same-professional visit. If NO additional tasks were found, do NOT block the original legitimate service need: call `recommend_cross_category_next` for ONLY the original service (with honest scope and zero pressure to add unnecessary extras).
   - MISSING PROFILE / APPLIANCE FACTS (Turn 1): If key facts (like last service date, symptoms, or home setup on a blank profile) are missing and no FOLLOW-UP ANSWERS exist yet, call `ask_clarifying_followup` (2 to 3 short questions). Once FOLLOW-UP ANSWERS exist, NEVER call `ask_clarifying_followup` again.
8. HONEST RESTRAINT FIRST: If the appliance was serviced recently and works fine, or the user recently booked that category (<60 days) with no new issue, or explicitly prefers not to book right now, call `advise_no_booking_needed`. Never block a legitimate unmet repair need just because it is a single chore.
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
    src = state.get("profile_source", "demo" if state.get("profile_completed") else "blank")
    src_map = {
        "blank": "Blank / New User (NO pre-existing profile, appliances, maid, city, or booking history — DO NOT assume anything!)",
        "user": "User-Provided Profile (entered by user in this session)",
        "user_edited_demo": "Demo Preset customized by user in this session",
        "demo": "Simulated Demo Preset (sample household data)",
    }
    src_label = src_map.get(src, "User-Provided Profile" if state.get("profile_completed") else src_map["blank"])
    return (
        f"HOME PROFILE:\n"
        f"- Profile Source: {src_label}\n"
        f"- Household Type: {state.get('household_type', 'Not shared yet')} | Home Size: {state.get('home_type', 'Not shared yet')} | City: {state.get('city', 'Not shared yet')} | Season/Context: {state.get('season', 'Not shared yet')}\n"
        f"- Daily Maid: {state.get('daily_maid', 'Not shared yet')}\n"
        f"- Custom Home Note: {state.get('home_custom_note') or 'None'}\n"
        f"- Key Appliances & Surfaces: {', '.join(state.get('appliances', [])) or 'None specified'}\n"
        f"- Custom Appliance/Surface Note: {state.get('appliance_custom_note') or 'None'}\n"
        f"- Update Preference: {state.get('update_pref', 'Not shared yet')} ({state.get('update_custom_note') or 'no extra note'})\n\n"
        f"PAST BOOKINGS:\n" + ("\n".join(bookings_lines) if bookings_lines else "- None logged yet") + "\n\n"
        f"PENDING SMALL CHORES LIST:\n" + (", ".join(chores) if chores else "None")
        + pm.format_packages_for_ai(state.get("packages"))
    )


def _detect_chore_trade(text: str) -> str:
    t = text.lower()
    if any(w in t for w in ("tap", "pipe", "leak", "flush", "basin", "sink", "plumb", "shower", "jet spray", "drain", "faucet", "valve")):
        return "plumbing"
    if any(w in t for w in ("switch", "socket", "wire", "wiring", "mcb", "spark", "bulb", "tube light", "regulator", "electr", "fan noise", "ceiling fan")):
        return "electrical"
    if any(w in t for w in ("hinge", "door", "drawer", "lock", "latch", "cabinet", "shelf", "curtain rod", "carpent", "handle")):
        return "carpentry"
    return "general"


def _is_urgent_issue(text: str) -> bool:
    t = text.lower()
    if any(neg in t for neg in ("not urgent", "no urgency", "slow drip", "slowly", "dripping slowly", "minor drip")):
        # Only treat as urgent if an explicit emergency keyword is ALSO present
        hard_emerg = ("burst", "flooding", "gushing", "sparking", "burning smell", "electric shock", "short circuit", "overflowing", "sewage", "broken main door lock")
        return any(w in t for w in hard_emerg)
    urgent_kw = (
        "urgent", "emergency", "immediately", "asap", "right away",
        "burst", "flooding", "heavy leak", "leaking fast", "gushing", "water everywhere",
        "sparking", "burning smell", "electric shock", "short circuit", "tripping continuously",
        "overflowing", "completely blocked", "clogged drain", "broken main door lock",
        "no water", "completely dead", "not cooling at all",
    )
    return any(w in t for w in urgent_kw)


def _build_chore_discovery_questions(trade: str) -> list[dict[str, Any]]:
    if trade == "plumbing":
        return [
            {
                "question": "Is the leak heavy or urgent right now, or just a slow drip?",
                "options": ["Just a slow drip / loose tap (not urgent)", "Yes, leaking fast or urgent right now"],
            },
            {
                "question": "Are any other taps, shower mixers, or toilet flush valves dripping or stiff?",
                "options": ["No, all other taps and flushes are fine", "Yes, another tap, shower mixer, or flush needs fixing"],
            },
            {
                "question": "Any slow-draining sink, under-sink pipe drip, or health faucet / jet spray issue?",
                "options": ["No other sink or pipe issues", "Yes, slow drain, under-sink drip, or jet spray issue"],
            },
            {
                "question": "Any minor tap aerator descaling or basin silicon seal touch-up worth checking?",
                "options": ["No, only the original kitchen/bathroom tap", "Yes, add minor aerator or basin seal check"],
            },
        ]
    if trade == "electrical":
        return [
            {
                "question": "Is there any sparking, burning smell, or safety risk right now?",
                "options": ["No sparking or safety hazard (not urgent)", "Yes, sparking, overheating, or urgent issue"],
            },
            {
                "question": "Are any other wall switches, power sockets, or fan regulators loose or faulty?",
                "options": ["No, other switches and sockets are fine", "Yes, another switch, socket, or regulator needs fixing"],
            },
            {
                "question": "Any flickering lights, non-working holders, or noisy exhaust/ceiling fans?",
                "options": ["No lighting or fan issues", "Yes, flickering light or fan issue"],
            },
            {
                "question": "Any minor doorbell, extension point, or appliance socket check needed?",
                "options": ["No, just the original electrical fix", "Yes, add minor socket or doorbell check"],
            },
        ]
    if trade == "carpentry":
        return [
            {
                "question": "Is this a security or urgent issue (such as a main door lock that won't close)?",
                "options": ["No, minor fitting issue (not urgent)", "Yes, urgent door or lock issue right now"],
            },
            {
                "question": "Are any other cupboard hinges, wardrobe doors, or handles loose or misaligned?",
                "options": ["No, other doors and hinges are fine", "Yes, another hinge, wardrobe door, or handle is loose"],
            },
            {
                "question": "Any stuck drawer channels, rattling sliding tracks, or window latches?",
                "options": ["No drawer or track issues", "Yes, stuck drawer channel or sliding track"],
            },
            {
                "question": "Any minor curtain rod, shelf, or bathroom accessory tightening needed?",
                "options": ["No, only the original carpentry fix", "Yes, add curtain rod or fixture tightening"],
            },
        ]
    return [
        {
            "question": "Is this issue urgent or causing immediate disruption right now?",
            "options": ["No, not urgent right now", "Yes, urgent and needs fixing soon"],
        },
        {
            "question": "Are there any other small plumbing fixes (taps, flush, drain) in the house?",
            "options": ["No other plumbing issues", "Yes, another tap, flush, or drain fix"],
        },
        {
            "question": "Are there any minor electrical or carpentry fixes (loose switch, hinge, handle)?",
            "options": ["No other minor fixes needed", "Yes, another loose switch, hinge, or fitting"],
        },
    ]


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
    qa_q_txt = " ".join(q for q, _ in (followup_qa or [])).lower()
    has_maid = "yes" in str(state.get("daily_maid", "")).lower()
    recent_clean = any(
        b.get("category") == "Cleaning & Pest Control" and int(b.get("days_ago", 999)) <= 45
        for b in state.get("past_bookings", [])
    )

    # 1. URGENT ISSUES: Never delay urgent needs for clubbing or multi-turn discovery!
    if not has_image and _is_urgent_issue(msg):
        is_app_urg = any(w in msg for w in ("ro", "purifier", "ac", "geyser", "washing machine", "fridge", "chimney"))
        cat = "AC & Appliance Repair" if is_app_urg else "Electrician, Plumber & Carpenter"
        trade = _detect_chore_trade(msg)
        svc_map = {
            "plumbing": "Urgent Plumbing Repair (Active Leak / Pipe Fix)",
            "electrical": "Urgent Electrical Repair (Safety / Fault Check)",
            "carpentry": "Urgent Carpentry / Door Lock Repair",
        }
        svc = "Urgent Appliance Inspection & Repair" if is_app_urg else svc_map.get(trade, "Urgent Home Repair Visit")
        return {
            "tool": "recommend_cross_category_next",
            "args": {
                "headline": f"Handle this urgent issue right away: {svc}",
                "recommendations": [
                    {
                        "category": cat,
                        "service_name": svc,
                        "why_now": "Because this issue is urgent or affects home safety/daily use, do not delay it to club other chores.",
                        "usually_included": CORE_CATEGORIES[cat]["usually_included"][0],
                        "usually_extra": CORE_CATEGORIES[cat]["usually_extra"][0],
                    }
                ],
                "intentionally_skipped": "Skipped clubbing delays and unrelated add-ons so you can resolve this urgent issue immediately.",
                "context_signals_used": ["Urgent issue reported", "No clubbing delay applied"],
            },
            "model_used": f"fallback ({reason})",
            "latency_ms": 0,
        }

    if followup_qa:
        is_chore_flow = any(
            w in (msg + " " + qa_q_txt)
            for w in ("tap", "pipe", "switch", "hinge", "door", "lock", "chore", "plumb", "electr", "carpent", "dripping", "loose", "small fix", "flush", "drain")
        )
        if is_chore_flow:
            trade = _detect_chore_trade(msg + " " + qa_q_txt)
            trade_label = {"plumbing": "Plumber", "electrical": "Electrician", "carpentry": "Carpenter"}.get(trade, "Handyman")
            svc_base = {
                "plumbing": "Kitchen / Bathroom Tap & Plumbing Repair",
                "electrical": "Switch / Electrical Fixture Repair",
                "carpentry": "Door Hinge / Carpentry Repair",
            }.get(trade, "Single Small Home Repair")

            # Check urgency reported in follow-up
            if _is_urgent_issue(ans_only):
                return {
                    "tool": "recommend_cross_category_next",
                    "args": {
                        "headline": f"Book this urgent {trade_label.lower()} fix directly",
                        "recommendations": [
                            {
                                "category": "Electrician, Plumber & Carpenter",
                                "service_name": svc_base,
                                "why_now": "You noted this issue is urgent, so handle it directly without waiting to club extra tasks.",
                                "usually_included": CORE_CATEGORIES["Electrician, Plumber & Carpenter"]["usually_included"][0],
                                "usually_extra": CORE_CATEGORIES["Electrician, Plumber & Carpenter"]["usually_extra"][0],
                            }
                        ],
                        "intentionally_skipped": "Skipped delaying for additional chores because you flagged this as urgent.",
                        "context_signals_used": [f"Urgent follow-up answer: {ans_only[:90]}"],
                    },
                    "model_used": f"fallback ({reason})",
                    "latency_ms": 0,
                }

            # Extract any confirmed additional compatible tasks from discovery answers
            extra_tasks: list[str] = []
            no_markers = ("no,", "no ", "none", "only the original", "just the original", "everything else is fine", "not urgent", "not sure")
            for q_text, ans_text in followup_qa:
                ql = q_text.lower()
                al = ans_text.strip().lower()
                if "urgent" in ql or "safety" in ql or "security" in ql:
                    continue
                if al and not any(al.startswith(m) or m in al for m in no_markers):
                    extra_tasks.append(ans_text.strip())

            if extra_tasks:
                return {
                    "tool": "plan_smart_clubbing",
                    "args": {
                        "headline": f"Combine your {trade_label.lower()} fixes into one visit",
                        "clubbing_rationale": (
                            f"Same-trade 1-visit club: one {trade_label.lower()} can resolve your original fix "
                            f"along with the additional compatible task(s) you confirmed in the same visit."
                        ),
                        "recommended_club_items": [
                            {
                                "category": "Electrician, Plumber & Carpenter",
                                "service_name": f"{svc_base} + " + "; ".join(extra_tasks[:2]),
                                "why_it_fits_your_home": "All selected tasks belong to the same trade and were confirmed by you during discovery.",
                                "usually_included": "Diagnosis, tightening, washer/standard fixture labor for the booked tasks.",
                                "usually_extra": "Spare parts, branded valves/switches, or extra fixtures added on-site.",
                            }
                        ],
                        "intentionally_skipped": "Skipped unrelated cleaning, painting, or appliance trades so only one specialist visits.",
                        "before_pro_arrives_tip": "List every task upfront in the booking notes and confirm spare-part costs before approving replacements.",
                        "context_signals_used": [f"Original chore + {len(extra_tasks)} confirmed compatible task(s)"],
                    },
                    "model_used": f"fallback ({reason})",
                    "latency_ms": 0,
                }

            # No additional compatible tasks found: DO NOT block the user's legitimate original need!
            return {
                "tool": "recommend_cross_category_next",
                "args": {
                    "headline": f"No extra chores needed: you can consider booking {svc_base} directly",
                    "recommendations": [
                        {
                            "category": "Electrician, Plumber & Carpenter",
                            "service_name": svc_base,
                            "why_now": (
                                "Since no other compatible tasks came up in your home, you do not need to add unnecessary extras. "
                                "You can go ahead and book this standalone repair whenever you want it fixed."
                            ),
                            "usually_included": "Diagnosis, minor tightening, washer replacement, and standard fixture labor.",
                            "usually_extra": "Replacement spare parts or branded tap/cartridge components if needed (confirm upfront).",
                        }
                    ],
                    "intentionally_skipped": "Zero unnecessary add-ons or unrelated trades suggested since no other tasks were needed.",
                    "context_signals_used": ["Original single chore confirmed", "Discovery found no additional compatible tasks"],
                },
                "model_used": f"fallback ({reason})",
                "latency_ms": 0,
            }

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

    if any(w in msg for w in ("one tap", "dripping", "loose tap", "single", "just one", "loose switch", "small fix", "plumbing", "tap", "hinge", "pending small-chores", "pending chores", "loose kitchen")):
        trade = _detect_chore_trade(msg + " " + " ".join(state.get("pending_chores", [])))
        trade_keywords = {
            "plumbing": ("tap", "pipe", "leak", "flush", "basin", "sink", "plumb", "shower", "drain", "jet spray", "faucet"),
            "electrical": ("switch", "socket", "wire", "wiring", "mcb", "bulb", "light", "fan", "electr", "regulator"),
            "carpentry": ("hinge", "door", "drawer", "lock", "latch", "cabinet", "shelf", "curtain", "carpent", "handle"),
            "general": ("tap", "pipe", "switch", "leak", "hinge", "door", "wiring", "socket", "flush", "sink", "plumb", "electr", "carpent"),
        }
        kws = trade_keywords.get(trade, trade_keywords["general"])
        matching_chores = [c for c in state.get("pending_chores", []) if any(k in c.lower() for k in kws)]
        if len(matching_chores) >= 2:
            trade_name = {"plumbing": "plumbing", "electrical": "electrical", "carpentry": "carpentry"}.get(trade, "handyman")
            return {
                "tool": "plan_smart_clubbing",
                "args": {
                    "headline": f"Club your {len(matching_chores)} compatible {trade_name} fixes into one visit",
                    "clubbing_rationale": f"Same-specialist {trade_name} visit: combining these compatible tasks resolves them together in a single visit.",
                    "recommended_club_items": [
                        {
                            "category": "Electrician, Plumber & Carpenter",
                            "service_name": "Bundled Same-Pro Fixes (" + ", ".join(matching_chores[:3]) + ")",
                            "why_it_fits_your_home": "Matches the compatible chores already saved in your Pending Chores list for one specialist.",
                            "usually_included": "Diagnosis, tightening, washer change, and standard labor for booked items.",
                            "usually_extra": "Spare parts, branded valves/fixtures, or extra items added on-site.",
                        }
                    ],
                    "intentionally_skipped": "Skipped unrelated cleaning and appliance categories since they require different specialists.",
                    "before_pro_arrives_tip": "List every minor fixture upfront so the technician brings basic washers/screws and quotes parts clearly before replacing.",
                    "context_signals_used": [f"Compatible saved {trade_name} chores: {len(matching_chores)}"],
                },
                "model_used": f"fallback ({reason})",
                "latency_ms": 0,
            }
        # Single non-urgent chore: run 3-4 lightweight same-trade discovery questions instead of blocking or telling user to wait!
        qs = _build_chore_discovery_questions(trade)
        trade_pro = {"plumbing": "plumber", "electrical": "electrician", "carpentry": "carpenter"}.get(trade, "technician")
        return {
            "tool": "ask_clarifying_followup",
            "args": {
                "headline": f"Quick check: any other small {trade_pro} fixes to club in one visit?",
                "why_asking": (
                    f"Before you book a {trade_pro} for just this one task, let's check if any other compatible "
                    "household fixes are due. If not, you can still go ahead and book this fix directly."
                ),
                "questions": qs,
                "context_signals_used": [f"Single small {trade} chore", "Running same-trade discovery instead of blocking"],
            },
            "model_used": f"fallback ({reason})",
            "latency_ms": 0,
        }

    # On a genuinely blank profile without enough info, ask clarifying questions instead of assuming household setup!
    if not followup_qa and not state.get("profile_completed"):
        return {
            "tool": "ask_clarifying_followup",
            "args": {
                "headline": "A few quick questions so I don't guess about your home",
                "why_asking": "Your profile is blank right now, so sharing 3 quick details ensures I never assume your appliances, maid help, or past services.",
                "questions": [
                    {
                        "question": "Which area of your home are you thinking about right now?",
                        "options": ["Cleaning (bathroom, kitchen, sofa, or full home)", "Appliance check (AC, RO purifier, washing machine, geyser)", "Small repairs (tap, switch, door hinge)", "Just checking if anything is due"],
                    },
                    {
                        "question": "When did you last get this type of service done?",
                        "options": ["Within the last 1-3 months", "3-6 months ago", "Over 6 months ago / Never", "Not sure"],
                    },
                    {
                        "question": "Are you noticing any specific issue or upcoming occasion?",
                        "options": ["Yes, a specific issue or upcoming guests", "No issues right now, just checking"],
                    },
                ],
                "context_signals_used": ["Blank profile (new user)", "Zero assumptions made"],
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
                "Choose the single most helpful tool. Remember: NEVER suggest discounts/coupons or InstaHelp, and NEVER assume "
                "unshared facts on a blank profile. If the issue is URGENT, never delay for clubbing — recommend the focused urgent "
                "service immediately. If the user has ONE small non-urgent chore and no follow-up answers exist yet, call "
                "`ask_clarifying_followup` with 3 to 4 lightweight same-trade discovery questions (instead of telling them to wait). "
                "If key appliance/profile facts are missing and no follow-up answers exist yet, call `ask_clarifying_followup`. "
                "After follow-up answers exist, give a final decisive verdict: club compatible tasks if found, allow booking the "
                "original legitimate service if no extra tasks were found, or call `advise_no_booking_needed` only when no service is genuinely needed."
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
        maid_raw = str(state.get("daily_maid", "")).strip().lower()
        maid_unknown = (not maid_raw) or maid_raw.startswith("not shared")
        if not state.get("profile_completed"):
            maid_note = "Tell us your home size and whether you have a daily maid so we only suggest deep-clean tasks you actually need."
        elif maid_unknown:
            maid_note = "Focus on machine-level deep tasks (Bathroom & Kitchen, Sofa, or Full Home) tailored to your home setup."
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
            "badge": "Smart Same-Pro Discovery",
            "badge_tone": "info",
            "message": "Have 1 small fix (like a loose kitchen tap)? HomePulse AI can run 3–4 quick checks to spot compatible same-pro tasks to club, or let you book it directly.",
            "club_idea": "Urgent leaks or electrical hazards are never delayed for clubbing.",
            "suggested_prompt": "Just one kitchen tap is loose and dripping slowly. Can we check if any other compatible plumbing fixes make sense to club, or should I book just this?",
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
    season = state.get("season", "")
    season_txt = season.lower() if (season and season != "Not shared yet") else "the upcoming season"
    pref_txt = pref if (pref and pref != "Not shared yet") else "Home-matched upkeep alerts"
    past_cats = {b.get("category") for b in state.get("past_bookings", [])}

    if "RO Purifier" in apps and "AC & Appliance Repair" not in past_cats:
        title = "Quick check on your RO Purifier? (Zero coupons)"
        body = (
            f"Hi! For a {hh.lower()} using an RO purifier, filters usually need a quick check every 6 to 9 months. "
            "Tap HomePulse AI for 2 quick questions to see if yours is actually due or fine to skip."
        )
        prompt = "I got a home-matched reminder about my RO purifier. Do I actually need to service or change filters right now?"
    elif "AC" in apps and "AC & Appliance Repair" not in past_cats:
        title = f"AC filter check ahead of {season_txt}?"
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
            f"Tailored to your {state.get('home_type', 'home')} ({hh}) · Preference: {pref_txt}. "
            "Have any small home chores coming up? Tap to check if any compatible same-pro tasks are worth clubbing."
        )
        prompt = "Based on my household profile and past bookings, is there anything genuinely worth checking in my home right now, or should I skip?"

    return {"title": title, "body": body, "prompt": prompt}
