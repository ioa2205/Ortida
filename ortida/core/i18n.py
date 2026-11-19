"""Localization catalogs, display labels, and request context for Ortida."""

from __future__ import annotations

from django.conf import settings
from django.http import Http404
from django.utils import translation
from django.utils.translation import gettext_lazy as _

LANGUAGES = {"uz": ("uz-Latn", "O‘zbekcha"), "ru": ("ru", "Русский"), "en": ("en", "English")}

LABELS = {
    # Navigation & global chrome (4-item clean nav)
    "skip": _("Skip to main content"),
    "language": _("Language"),
    "home": _("Discover"),
    "brands_and_creators": _("Directory"),
    "index": _("Directory"),
    "records_nav": _("Records"),
    "offers_nav": _("Promo codes"),
    "changes_nav": _("Changed posts"),
    "compare_nav": _("Compare"),
    "map": _("Map"),
    "coverage": _("Coverage"),
    "methodology": _("Methodology"),
    "submit_nav": _("Submit post"),
    "admin_dashboard": _("Admin"),
    "review_queue": _("Review queue"),
    "brand_tagline": _("Public archive · Uzbekistan"),
    "footer": _("Every entry links to its primary source. Check the evidence yourself."),

    # Singular count nouns (fixes Uzbek '8 bloger · 10 dalil' numeral grammar!)
    "count_creator": _("creator"),
    "count_brand": _("brand"),
    "count_record": _("record"),
    "count_post": _("post"),
    "count_promo": _("promo code"),
    "count_source": _("source"),
    "count_partner": _("partner"),

    # Homepage (Design C — Signal Lab + Design A waves)
    "home_kicker": _("Public archive · Uzbekistan"),
    "home_title": _("Connections behind the ad"),
    "home_deck": _("Open record of creator promotions, own businesses, and promo codes in Uzbekistan."),
    "home_search_placeholder": _("Search a creator, brand, promo code, or paste a t.me/ / instagram.com/ link…"),
    "home_search_button": _("Check"),
    "home_quick_filters": _("Quick filters:"),
    "home_play_map_cta": _("2024–2026 wave map"),
    "home_link_unlogged": _("Not in the archive yet — submit this post for review →"),
    "home_link_found": _("Found in archive:"),

    # 3 Visual Story Frames on Homepage
    "story_wave_badge": _("Wave · 01"),
    "story_wave_title_suffix": _("creators in one wave"),
    "story_own_badge": _("Ownership · 02"),
    "story_own_sector": _("Education & business"),
    "story_own_inset": _("Third-party ad vs. own business"),
    "story_own_count_label": _("founder records"),
    "story_own_title": _("Who promotes their own business?"),
    "story_own_desc": _("Founders’ schools, restaurants, and agencies shown separately from regular third-party ads."),
    "story_promo_badge": _("Discounts · 03"),
    "story_promo_inset": _("Verified promo codes"),
    "story_promo_cta": _("1-click copy →"),
    "story_promo_title": _("Real creator promo codes"),
    "story_promo_desc": _("Actual discount codes recorded from public posts — who shared each code and when."),

    # Timeline Ribbon & Wave Cards
    "timeline_ribbon_title": _("Live map over time (2024 — 2026)"),
    "timeline_ribbon_desc": _("Watch major creator ad waves light up month by month in animation"),
    "home_campaigns_title": _("Multi-creator ad waves"),
    "home_campaigns_intro": _("Brands promoted simultaneously across several public creator channels."),
    "home_sectors_title": _("By industry"),
    "home_sectors_intro": _("Explore documented promotions by sector."),
    "home_recent_title": _("Latest verified records"),
    "home_vanished_title": _("Changed or unavailable sources"),
    "home_vanished_intro": _("Documented posts whose original link later changed or disappeared."),
    "home_vanished_empty": _("No public records are currently flagged as unavailable or changed."),
    "home_open_map": _("Open map"),
    "home_all_records": _("All records"),
    "home_all_offers": _("All codes"),
    "home_all_changes": _("All alerts"),
    "home_compare_cta": _("Compare"),
    "home_submit_cta": _("Submit a link"),

    # Copy / Share micro-actions
    "copy_code": _("Copy"),
    "copied_code": _("Copied ✓"),
    "share_telegram": _("Share on Telegram"),
    "other_offers_title": _("Other documented offers (no code)"),
    "active_codes_title": _("Copyable promo codes"),

    # Living Map Lenses & Controls
    "lens_all": _("All"),
    "lens_waves": _("Ad waves"),
    "lens_own": _("Own ventures"),
    "lens_promos": _("Promo codes"),
    "lens_disclosed": _("Disclosed ads"),
    "map_play": _("Play"),
    "map_pause": _("Pause"),
    "map_all_time": _("All time"),
    "map_path_btn": _("Find path"),
    "map_path_pick_a": _("Click first node or search…"),
    "map_path_pick_b": _("Now click second node…"),
    "map_path_clear": _("Clear path"),
    "map_path_none": _("No documented link between these two."),
    "map_path_steps": _("steps"),
    "map_hover_hint": _("Drag any node · Hover to spotlight · Click to inspect"),
    "map_mode_constellation": _("Network"),
    "map_mode_sectors": _("Sectors"),
    "map_mode_orbit": _("Orbit"),
    "map_tour_btn": _("Tour"),
    "map_tour_stop": _("Stop tour"),
    "map_timeline_btn": _("Timeline"),
    "map_sector_btn": _("Sector"),

    # Search, directory & ledger
    "search": _("Search"),
    "search_placeholder": _("Names, brands, handles, promo codes…"),
    "map_search": _("Search creators, brands, promo codes…"),
    "apply": _("Apply"),
    "clear": _("Clear"),
    "filters": _("Filters"),
    "from": _("From"),
    "to": _("To"),
    "include_undated": _("Include undated records"),
    "relationship": _("Relationship"),
    "all_relationships": _("All relationships"),
    "sector": _("Sector"),
    "all_sectors": _("All sectors"),
    "disclosure_filter": _("Ad disclosure"),
    "disclosure_any": _("Any"),
    "disclosure_yes": _("Disclosure recorded"),
    "disclosure_no": _("No disclosure recorded"),
    "entity_index": _("Creators & organizations"),
    "index_intro": _("Look up a creator, brand, developer, or school to see its documented public history."),
    "all_entities": _("All entries"),
    "entity_type": _("Type"),
    "entities_shown": _("entries"),
    "evidence_ledger": _("Evidence ledger"),
    "ledger_intro": _("Chronological log of verified connections with direct source links."),
    "export_csv": _("Export CSV"),
    "export_json": _("Export JSON"),

    # Creator & Brand dossiers
    "creators": _("Creators"),
    "organizations": _("Brands & organizations"),
    "observations": _("Records"),
    "counterparts": _("Connected entities"),
    "disclosed_count": _("Explicit ad labels"),
    "own_ventures_count": _("Own businesses"),
    "unavailable_count": _("Unavailable sources"),
    "own_ventures_title": _("Own businesses & founder ties"),
    "own_ventures_note": _("Documented founder or operator roles named in public sources, shown separately from third-party ads."),
    "creator_account": _("Open account"),
    "creator_source": _("Profile verification source"),
    "creator_checked": _("Profile verified"),
    "account_coverage": _("Review coverage"),
    "account_coverage_intro": _("Sources reviewed for each creator, date windows checked, and remaining gaps."),
    "account_coverage_note": _("Each line records only the named source and date span actually reviewed."),
    "account_unreviewed": _("Primary feed not fully reviewed yet"),
    "account_checked": _("Scoped review recorded"),
    "review_query_dates": _("Dates checked"),
    "review_items": _("Items reviewed"),
    "open_profile": _("Open dossier"),
    "open_record": _("Open receipt"),
    "original_source": _("Open original post"),
    "show_ego_map": _("Show connection map"),
    "timeline_title": _("Activity by month"),
    "shared_brands_title": _("Creators who promoted this also promoted"),
    "shared_creators_label": _("shared creators"),
    "compare_with": _("Compare"),
    "related_entities": _("Parent & related entities"),
    "course_curriculum": _("Sub-brands & courses"),
    "educator_specialty": _("Focus"),
    "source_period": _("Documented period"),

    # Record receipt & evidence facts
    "map_summary": _("What the source shows"),
    "verbatim_quote": _("Quote from source"),
    "evidence_basis": _("Source type"),
    "source_published": _("Published on"),
    "evidence_checked": _("Reviewed on"),
    "locator": _("Where in the source"),
    "ad_disclosure": _("Ad disclosure"),
    "disclosed_stamp": _("Ad label recorded"),
    "no_disclosure": _("No ad label recorded"),
    "offer": _("Offer / promo details"),
    "promo_code": _("Promo code"),
    "offer_note": _("Recorded from the original post; current availability may differ."),
    "automated_check": _("Source availability"),
    "source_changed": _("Source changed after initial check. Verify the original post directly."),
    "source_problem": _("Original source could not be reached on the latest check."),
    "compensation_unknown": _("Whether payment took place is not established from this source alone."),
    "founding_scope": _("Founder credit reflects the public source; current shareholding requires separate registry evidence."),
    "scope_boundary": _("No relationship is implied beyond the cited records."),
    "undated": _("Undated"),
    "copy_citation": _("Copy citation"),
    "citation_copied": _("Citation copied"),
    "official_responses": _("Official responses & notes"),
    "report_or_reply": _("Report an error or submit an official response"),
    "report_intro": _("Spotted an error, or representing this creator or brand? Submit a note for editorial review. Nothing is published automatically."),
    "response_kind": _("Type"),
    "response_kind_correction": _("Report a factual error"),
    "response_kind_reply": _("Official response from creator / brand"),
    "author_name": _("Your name or organization (optional for error reports)"),
    "author_role": _("Role (e.g. Creator, PR representative)"),
    "explanation": _("Details"),
    "evidence_url": _("Supporting link (optional, HTTPS)"),
    "submit_button": _("Send for review"),
    "response_received": _("Received. An editor will review your note before making any change."),

    # Compare, Offers, Changes, Submit
    "compare_title": _("Compare side by side"),
    "compare_intro": _("Compare two creators or two brands to inspect shared connections, timelines, and disclosure habits."),
    "compare_first": _("First entity"),
    "compare_second": _("Second entity"),
    "compare_run": _("Compare"),
    "compare_shared": _("Shared connections"),
    "compare_only_a": _("Only in first"),
    "compare_only_b": _("Only in second"),
    "compare_presets": _("Quick comparisons"),
    "compare_empty": _("Choose two creators or two brands to compare their documented records."),
    "offers_title": _("Promo codes & offers"),
    "offers_intro": _("Documented discount codes and commercial offers recorded from public creator posts."),
    "offers_empty": _("No documented offers match this search."),
    "changes_title": _("Changed & unavailable sources"),
    "changes_intro": _("Public entries whose original source link changed text or became unavailable on re-check."),
    "changes_empty": _("No verified records are currently marked unavailable or changed."),
    "submit_title": _("Submit a public post"),
    "submit_intro": _("Paste a public Telegram, YouTube, Instagram, or news URL showing a promotion or partnership. Editors review every tip before publishing."),
    "submit_url": _("Public post URL (HTTPS)"),
    "submit_creator": _("Creator name or @handle (optional)"),
    "submit_brand": _("Brand or organization (optional)"),
    "submit_note": _("What does the post show? (optional)"),
    "submit_success": _("Thank you. Your link is in the editorial review queue."),
    "submit_rate_limit": _("Too many submissions this hour. Please try again later."),

    # Network map
    "map_title": _("Network map"),
    "map_heading": _("Creator & brand map"),
    "map_intro": _("Explore documented connections visually. Click any node or line to read its primary source."),
    "map_filter": _("Filter map"),
    "map_kinds": _("Highlight type"),
    "map_overview": _("Overview"),
    "map_entities": _("Entities"),
    "map_records": _("Records"),
    "map_sources": _("Sources"),
    "map_featured": _("Selected entries"),
    "map_browse": _("Browse all entries"),
    "map_names": _("Labels"),
    "map_key": _("Key"),
    "map_all": _("All"),
    "map_off": _("Off"),
    "map_network": _("Network"),
    "map_orbit": _("Orbit"),
    "map_clusters": _("Clusters"),
    "map_flow": _("Flow"),
    "map_close": _("Close panel"),
    "map_open": _("View on map"),
    "map_back": _("Back"),
    "map_empty": _("No verified public connections recorded for this profile yet."),
    "map_no_records": _("No matching records in this view."),
    "map_panel": _("Entry inspector"),
    "map_count": _("Connections"),
    "map_clear_focus": _("Show full map"),
    "map_visible": _("records shown"),
    "map_filter_empty": _("No records match these filters."),
    "map_date_filter": _("Source date"),
    "map_graph_note": _("Lines group repeated observations between the same two entities. Select a line for exact dates and sources."),
    "selection_outside": _("This selection is outside the active filters."),
    "focus": _("Focus connections"),
    "fit": _("Fit to screen"),
    "zoom_in": _("Zoom in"),
    "zoom_out": _("Zoom out"),
    "high_risk_only": _("Watchlist / flagged only"),
    "high_risk_flag": _("Flagged entity"),
    "error": _("Please check your input"),

    # Coverage & Methodology
    "coverage_intro": _("What Ortida covers, when sources were last checked, and where gaps remain."),
    "coverage_scope": _("Scope"),
    "coverage_scope_text": _("Ortida documents selected public accounts and publisher listings. Absence of a record does not mean no commercial activity occurred."),
    "coverage_refresh": _("Monitored sources"),
    "refresh_interval": _("Interval"),
    "next_check": _("Next check"),
    "last_check": _("Last check"),
    "hours": _("hours"),
    "refresh_sources": _("Active monitors"),
    "refresh_scope": _("Automated checks inspect public Telegram feeds and YouTube RSS feeds on a schedule. Stories and private posts are not automatically captured."),
    "manual_sources": _("Manually checked sources"),
    "manual_sources_note": _("Instagram posts, campaign decks, and websites checked manually retain their review date."),
    "method_scope_title": _("What Ortida records"),
    "method_scope": _("Ortida logs dated public promotions, campaign credits, promo codes, collaborations, and founder roles connected to Uzbekistan. Every entry links to a named primary source."),
    "method_read_title": _("Facts, not scores"),
    "method_read": _("Ortida does not assign trust scores, estimate fees, or accuse anyone of hidden payments. Readers see the exact quote, disclosure status, and primary source."),
    "method_evidence_title": _("Evidence boundaries"),
    "method_evidence": _("An observed promotion shows an explicit endorsement, offer, or advertising call to action. Payment, current shareholding, and continuing contracts require separate primary evidence."),
    "method_dates_title": _("Dates and availability checks"),
    "method_dates": _("Publication date, editorial review date, and automated availability check are tracked separately. If a source later changes or disappears, Ortida records that status without inventing claims."),
    "method_limits_title": _("Corrections and right of reply"),
    "method_limits": _("Any reader, creator, or organization can report an error or submit an official response on a record page. Verified responses are published beside the entry."),
    "method_preview": _("Every public record on Ortida has passed staff review or strict verbatim-quote verification."),
    "lead_previous": _("Previous"),
    "lead_next": _("Next"),

    # Admin dashboard labels
    "ai_metrics": _("AI & Model Routing"),
    "user_analytics": _("User Analytics"),
    "pipeline_status": _("Pipeline Status"),
    "high_risk_watch": _("Watchlist"),
    "model_flash_lite": _("Gemini Flash Lite"),
    "model_flash_38": _("Gemini Flash 3.8"),
    "token_usage": _("Token usage"),
    "api_cost": _("API cost (USD)"),
    "active_visitors": _("Active visitors"),
    "page_views": _("Page views"),
    "clicks": _("Map & evidence clicks"),
    "search_queries": _("Search queries"),
    "top_connections": _("Most-viewed records"),
    "run_pipeline": _("Run pipeline batch"),
    "seed_network": _("Sync snapshot"),
}

SECTOR_LABELS = {
    "real_estate": _("Real estate & developers"),
    "fintech": _("Fintech & banks"),
    "edtech": _("Education & courses"),
    "retail": _("Retail & delivery"),
    "telecom": _("Telecom & digital"),
    "auto_travel": _("Auto & travel"),
    "food": _("Food & dining"),
    "beauty": _("Beauty & goods"),
    "media": _("Media & agencies"),
    "other": _("Other"),
}

PREVIEW_KINDS = {
    "creator": _("Creator"),
    "brand": _("Brand"),
    "company": _("Company"),
    "public_figure": _("Public figure"),
    "it_course": _("IT course"),
    "learning_center": _("Learning center"),
    "educator": _("Educator"),
    "promo_network": _("Promo network"),
    "investigated": _("Under scrutiny"),
    "media": _("Media"),
    "organization": _("Organization"),
    "event": _("Event"),
    "agency": _("Agency"),
}

PREVIEW_RELATIONS = {
    "promotion": _("Promotion"),
    "campaign": _("Campaign"),
    "collaboration": _("Collaboration"),
    "credit": _("Episode credit"),
    "award": _("Award listing"),
    "contact": _("Ad contact"),
    "founding": _("Founder credit"),
    "teaches_at": _("Teaches at"),
    "instructs_course": _("Course instructor"),
    "offers_course": _("Offers course"),
    "network_member": _("Network member"),
    "high_risk_promo": _("Flagged promotion"),
    "affiliated_with": _("Corporate tie"),
}

RISK_LABELS = {
    "none": _("No flag"),
    "watch": _("Watchlist"),
    "elevated": _("Elevated scrutiny"),
    "high_risk": _("Financial controversy"),
    "investigated": _("Investigated entity"),
}

PREVIEW_BASES = {
    "post": _("Creator post"),
    "publisher": _("Publisher listing"),
    "document": _("Primary document"),
    "report": _("News / press report"),
}

PREVIEW_RECORD_STATUSES = {
    "candidate": _("Pending review"),
    "accepted": _("Quote verified"),
    "reviewed": _("Editor reviewed"),
    "rejected": _("Rejected"),
}

PREVIEW_SOURCE_STATES = {
    "unchecked": _("Not re-checked"),
    "available": _("Live"),
    "ok": _("Live"),
    "quote_found": _("Quote live"),
    "target_named": _("Source live"),
    "changed": _("Changed"),
    "not_found": _("Unavailable"),
    "unavailable": _("Unavailable"),
    "blocked": _("Access blocked"),
    "rate_limited": _("Rate limited"),
    "redirected": _("Redirected"),
    "error": _("Check failed"),
    "fetch_error": _("Check failed"),
    "manual_check": _("Checked manually"),
    "unsupported": _("Manual check only"),
}


def local_creator_preview_available(request) -> bool:
    return bool(
        (settings.DEBUG or settings.CREATOR_PREVIEW)
        and not settings.ON_RAILWAY
        and request.META.get("REMOTE_ADDR") in {"127.0.0.1", "::1"}
    )


def creator_preview_available(request) -> bool:
    """Ortida 2.0 serves the unified public archive everywhere."""
    return True


def admin_dashboard_authorized(request) -> bool:
    if local_creator_preview_available(request):
        return True
    user = getattr(request, "user", None)
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "is_superuser", False):
        return True
    from .models import EditorialMembership

    return EditorialMembership.objects.filter(user=user).exists()


def context(request):
    locale = getattr(request, "locale", "uz")
    route = request.resolver_match.url_name if request.resolver_match else ""
    return {
        "locale": locale,
        "html_lang": LANGUAGES[locale][0],
        "languages": LANGUAGES,
        "t": LABELS,
        "sector_labels": SECTOR_LABELS,
        "route_name": route,
        "admin_dashboard_authorized": admin_dashboard_authorized(request),
    }


def set_locale(request, locale: str) -> None:
    if locale not in LANGUAGES:
        raise Http404
    request.locale = locale
    translation.activate(locale)
