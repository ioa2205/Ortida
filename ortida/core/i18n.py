from django.conf import settings
from django.http import Http404
from django.utils import translation
from django.utils.translation import gettext_lazy as _

LANGUAGES = {"uz": ("uz-Latn", "O‘zbekcha"), "ru": ("ru", "Русский"), "en": ("en", "English")}

LABELS = {
    "subject": _("Subject"), "target": _("Target"), "dates": _("Dates"),
    "financial_stage": _("Financial stage"), "compensation": _("Compensation"), "amount": _("Amount"),
    "ownership_basis": _("Ownership basis"), "share": _("Share"), "source_published": _("Source publication date"),
    "compensation_unknown": _("Whether compensation was received is not established."),
    "cash_unknown": _("Whether cash compensation was received is not established."),
    "payment_completion_unknown": _("Completion of payment is not established."),
    "amount_unknown": _("The amount is not established."),
    "scope_boundary": _("No broader relationship is established beyond this documented scope."),
    "receipt_title": _("Request received"), "submitted": _("Submitted"),
    "receipt_note": _("Synthetic rehearsal. This private receipt is accessible only in the browser session that submitted it."),
    "rehearsal_notice": _("Synthetic rehearsal only. Do not include personal data or confidential documents. This is not a secure whistleblower channel. No real editorial response time is promised."),
    "status": _("Status"), "language": _("Language"), "skip": _("Skip to main content"),
    "explore": _("Explore"), "methodology": _("Methodology"), "coverage": _("Coverage"),
    "synthetic": _("Fictional demonstration · No real-world claims"),
    "creators": _("Creators"),
    "creator_preview": _("Preview · Public profile references"),
    "creator_search": _("Name or @handle"), "creator_platform": _("Platform"),
    "all_platforms": _("All platforms"), "creator_results": _("profiles shown"),
    "creator_empty": _("No creators match these filters."), "creator_back": _("Back to creators"),
    "creator_account": _("Open account"), "creator_source": _("Profile reference"),
    "creator_checked": _("Source checked"),
    "index": _("Index"), "map_title": _("Creator network"), "local_preview": _("Creator preview"),
    "map_heading": _("Uzbekistan’s creator network"),
    "map_intro": _("Public promotions, campaigns and credits. Select a point or a line to open its sources."),
    "map_search": _("Search creators, brands, shows…"), "map_filter": _("Filter connections"),
    "map_kinds": _("Highlight a type"), "map_overview": _("Overview"),
    "map_entities": _("Entities"), "map_records": _("Records"), "map_sources": _("Sources"),
    "map_featured": _("Selected records"), "map_browse": _("Browse all records"),
    "map_names": _("Names"), "map_key": _("Key"), "map_all": _("All"), "map_off": _("Off"),
    "map_network": _("Network"), "map_orbit": _("Orbit"), "map_close": _("Close details"),
    "map_open": _("Show on map"), "map_back": _("Back to map"), "export_csv": _("Export CSV"),
    "map_empty": _("This profile has no sourced connections yet."),
    "map_no_records": _("No sourced connections in this view."),
    "map_summary": _("What the source shows"), "map_panel": _("Record inspector"),
    "map_count": _("Connections"),
    "entity_index": _("People & organizations"), "evidence_ledger": _("Evidence ledger"),
    "index_intro": _("Follow a creator, brand or organization through its documented public activity."),
    "ledger_intro": _("Dated observations with direct links to the material behind each connection."),
    "all_entities": _("All entities"), "entity_type": _("Entity type"),
    "entities_shown": _("entities shown"), "organizations": _("Brands & organizations"),
    "profile": _("Profile"), "profile_overview": _("Profile overview"),
    "observations": _("Observations"), "counterparts": _("Connected entities"),
    "source_period": _("Source publication period"), "evidence_checked": _("Evidence checked"),
    "open_record": _("Open record"), "open_profile": _("Open profile"),
    "original_source": _("Original source"), "ad_disclosure": _("Disclosure in the source"),
    "no_disclosure": _("No explicit disclosure recorded"), "offer": _("Offer described in the source"),
    "offer_note": _("Historical offer. Availability and terms may have changed."),
    "automated_check": _("Automated source check"), "check_pending": _("Awaiting a source check"),
    "source_changed": _("The source has changed since its baseline check. Review the original before relying on this record."),
    "source_problem": _("The latest automatic check could not verify this source. The recorded observation needs a manual check."),
    "map_connections": _("Distinct connections"), "map_focus": _("Focus this connection"),
    "map_clear_focus": _("Show whole network"), "map_visible": _("observations in view"),
    "map_filter_empty": _("No observations match these filters."), "map_date_filter": _("Source dates"),
    "map_graph_note": _("Each line groups observations of the same relationship. Open it to inspect dates and sources."),
    "selection_outside": _("This selection is outside the current filters."),
    "coverage_intro": _("What this collection covers, how recently it was checked, and where gaps remain."),
    "coverage_scope": _("Collection scope"), "coverage_scope_text": _("Selected public creator and publisher pages. Counts describe the imported evidence and do not measure total activity or spending."),
    "account_coverage": _("Account coverage"),
    "account_coverage_intro": _("See which sources were checked for each creator, their query dates and the gaps that remain."),
    "account_coverage_note": _("Each result applies to the named source and date range. A labeled partnership search covers disclosures recorded by that service."),
    "account_unreviewed": _("Primary account content review pending"),
    "account_checked": _("Account content review recorded"),
    "review_query_dates": _("Dates queried"), "review_items": _("Items checked"),
    "coverage_refresh": _("Source refresh"), "refresh_interval": _("Check interval"),
    "next_check": _("Next check due"), "last_check": _("Last attempt"), "last_success": _("Last successful check"),
    "hours": _("hours"), "refresh_sources": _("Configured sources"), "refresh_candidates": _("Discovery queue"),
    "content_leads": _("Content leads"),
    "content_leads_intro": _("Review commercial cues from captions, source notes, images and clips before adding a connection."),
    "lead_priority": _("Review first"),
    "lead_priority_filter": _("Review priority"),
    "lead_media_review": _("Media review"),
    "lead_media_note": _("A caption check leaves the images and video unreviewed. A recorded media review describes only the material and scope supplied."),
    "lead_possible": _("Possible cue"),
    "lead_no_signal": _("No cue in supplied material"),
    "lead_rules": _("Text rules"),
    "lead_model": _("Gemini suggestion"),
    "lead_model_failed": _("Model check needs attention"),
    "lead_model_pending": _("Media needs inspection"),
    "lead_caption": _("Caption"),
    "lead_disclosure": _("Disclosure"),
    "lead_on_screen": _("On-screen text or visual"),
    "lead_speech": _("Spoken cue"),
    "lead_publisher": _("Publisher evidence"),
    "lead_image": _("Image"),
    "lead_video": _("Video"),
    "lead_code": _("Promo code"),
    "lead_action": _("Call to action"),
    "lead_credit": _("Campaign credit"),
    "lead_brand": _("Brand mention"),
    "lead_placement": _("Product placement"),
    "lead_bio": _("Profile bio"),
    "lead_coauthor": _("Co-author header"),
    "lead_profile_link": _("Linked profile"),
    "lead_role": _("Role stated in the source"),
    "lead_account_mention": _("Account mentioned"),
    "lead_target": _("Possible match"),
    "lead_coverage_note": _("The source and the cited moment are the evidence. Confirm the account, commercial cue and counterpart before recording a connection."),
    "lead_previous": _("Previous page"),
    "lead_next": _("Next page"),
    "candidates_note": _("Commercial keywords identify candidates. Attribution and relationship claims are checked before adding them to the map."),
    "refresh_scope": _("Daily checks cover the latest public posts on configured channels. Existing post references are checked every three days. Older posts, deleted material and unsupported pages leave gaps."),
    "refresh_running_note": _("The refresh worker checks due sources. Due dates remain visible if it stops."),
    "no_candidates": _("No new candidates awaiting review."), "manual_sources": _("Sources checked manually"),
    "manual_sources_note": _("Websites, video descriptions and documents requiring manual inspection retain their evidence-check date."),
    "needs_review": _("Needs review"), "method_scope_title": _("What is in this network"),
    "method_scope": _("Ortida records public commercial activity by selected creators and organizations. Promotions, campaign roles, founder credits and award listings have separate meanings. Each observation points to a specific source."),
    "founding_scope": _("A founder credit records the role named by the source. Ownership shares and current management require separate evidence."),
    "method_read_title": _("Read the observation before the pattern"),
    "method_read": _("A line groups observations with the same endpoints and relationship type. Its position and length are layout choices. Shared connections establish only the individual claims shown in their records."),
    "method_evidence_title": _("Evidence and uncertainty"),
    "method_evidence": _("Creator posts, publisher listings, primary documents and reporting are labeled separately. A promotion requires an explicit recommendation, offer or invitation. Payment, ownership and a continuing business relationship require their own evidence."),
    "method_dates_title": _("Dates and source checks"),
    "method_dates": _("Filters use source publication dates. Unknown dates remain visible unless excluded. The evidence-check date records a content review. Automatic checks record availability and changes to supported sources. A successful fetch alone does not confirm a claim."),
    "method_limits_title": _("Coverage and review"),
    "method_limits": _("This collection is partial. Discovery candidates enter a review queue, and imported observations retain their original scope. A missing connection gives no conclusion about activity outside the reviewed sources. Source changes are flagged for rechecking."),
    "method_preview": _("Records in this preview were checked during source research. Independent editorial review and formal release acceptance remain pending."),
    "eyebrow": _("Documented connections. Clear boundaries."),
    "headline": _("Every connection starts with evidence."),
    "intro": _("Explore who promoted what, when it happened, and what the sources actually support."),
    "search": _("Search"), "search_placeholder": _("Names, brands, products…"),
    "list": _("List"), "map": _("Map"), "timeline": _("Timeline"), "filters": _("Filters"),
    "apply": _("Apply filters"), "clear": _("Clear filters"), "from": _("From"), "to": _("To"),
    "relationship": _("Relationship"), "all_relationships": _("All relationships"),
    "evidence_basis": _("Evidence basis"), "all_evidence": _("All evidence"),
    "include_undated": _("Include undated records"), "date_axis": _("Date axis"),
    "event_axis": _("When it happened"), "publication_axis": _("When Ortida published it"),
    "records": _("matching records"), "version": _("Dataset version"),
    "inspect": _("Inspect record"), "view_evidence": _("View evidence"),
    "payment_unknown": _("Payment not established"), "fee_agreed": _("Fee agreement documented"),
    "payment_recorded": _("Payment recorded"), "reviewed": _("Editorial review · simulated"),
    "direct_observation": _("Direct observation"), "explicit_disclosure": _("Explicit disclosure"),
    "primary_documentation": _("Primary documentation"), "person": _("Person"), "brand": _("Brand"),
    "product": _("Product"), "organization": _("Organization"), "undated": _("Undated"),
    "evidence_spotlight": _("Evidence spotlight"), "supports": _("What this supports"),
    "unknowns": _("What remains unknown"), "original_language": _("Source text is shown in its original language."),
    "date_precision": _("Date precision"), "source": _("Source"), "locator": _("Exact locator"),
    "captured": _("Accessed / captured"), "published": _("Published in Ortida"),
    "correction": _("Request correction"), "back": _("Back to exploration"),
    "empty": _("No matching published records"), "empty_note": _("Change your filters. No matches do not prove that a relationship never existed."),
    "map_entry": _("Choose an entity to explore its connections"),
    "map_note": _("One step at a time. Position and proximity do not establish payment, control, or wrongdoing."),
    "neighbors": _("Equivalent relationship list"), "fit": _("Fit selection"), "zoom_in": _("Zoom in"), "zoom_out": _("Zoom out"),
    "showing": _("Displayed"), "total": _("total"), "more": _("Next page"),
    "no_monitoring": _("No real accounts monitored"), "coverage_note": _("These windows illustrate coverage states. They are not collection results."),
    "footer": _("A connection is a question to investigate. The source is where verification begins."),
    "error": _("Please check the filters"), "history": _("Revision history"),
    "translation_missing": _("Translation not yet available"), "focus": _("Explore connections"),
    "record": _("Record"), "scope": _("Scope"), "precision_note": _("Event dates and capture dates are separate."),
    "restricted": _("This record is currently unavailable"), "restricted_note": _("Current restrictions also apply to historical revisions and evidence."),
    "admin_dashboard": _("Admin dashboard"),
    "ai_metrics": _("AI & Model Routing"),
    "user_analytics": _("User Analytics"),
    "pipeline_status": _("Pipeline Status"),
    "high_risk_watch": _("High-risk & scandal watch"),
    "high_risk_only": _("High-risk & investigated only"),
    "high_risk_flag": _("High-risk / investigated entity"),
    "educator_specialty": _("Teaches / Specialty"),
    "course_curriculum": _("Course / Program"),
    "related_entities": _("Related courses, centers & affiliates"),
    "model_flash_lite": _("Gemini Flash Lite"),
    "model_flash_38": _("Gemini Flash 3.8"),
    "token_usage": _("Token usage"),
    "api_cost": _("API cost (USD)"),
    "active_visitors": _("Active visitors"),
    "page_views": _("Page views"),
    "clicks": _("Map & evidence clicks"),
    "search_queries": _("Search queries"),
    "top_connections": _("Most-viewed connections"),
    "run_pipeline": _("Run pipeline batch"),
    "seed_network": _("Sync expanded network"),
}
LEAD_CHANNELS = {
    "caption": LABELS["lead_caption"], "disclosure": LABELS["lead_disclosure"],
    "on_screen": LABELS["lead_on_screen"], "speech": LABELS["lead_speech"],
    "publisher": LABELS["lead_publisher"], "image": LABELS["lead_image"], "video": LABELS["lead_video"],
    "bio": LABELS["lead_bio"], "coauthor": LABELS["lead_coauthor"], "profile_link": LABELS["lead_profile_link"],
}
LEAD_CUES = {
    "disclosure": LABELS["lead_disclosure"], "promo_code": LABELS["lead_code"], "offer": LABELS["offer"],
    "action": LABELS["lead_action"], "campaign_credit": LABELS["lead_credit"],
    "brand_mention": LABELS["lead_brand"], "product_placement": LABELS["lead_placement"],
    "role_credit": LABELS["lead_role"], "account_mention": LABELS["lead_account_mention"],
    "coauthor": LABELS["lead_coauthor"],
}
LEAD_PRIORITY = {
    "review_first": LABELS["lead_priority"], "possible": LABELS["lead_possible"], "no_signal": LABELS["lead_no_signal"],
}
MEDIA_REVIEW_FILTERS = {"needed": _("Media review needed"), "complete": _("Media review recorded"),
                        "none": _("Text source")}

PREVIEW_KINDS = {
    "creator": _("Creator"),
    "brand": LABELS["brand"],
    "company": _("Company"),
    "public_figure": _("Public figure"),
    "it_course": _("IT course"),
    "learning_center": _("Learning center"),
    "educator": _("Educator"),
    "promo_network": _("Promo network"),
    "investigated": _("Investigated / High-risk"),
    "media": _("Media"),
    "organization": LABELS["organization"],
    "event": _("Event"),
    "agency": _("Agency"),
}
PREVIEW_RELATIONS = {
    "promotion": _("Promotion"), "campaign": _("Campaign"), "collaboration": _("Collaboration listed"),
    "credit": _("Episode credit"), "award": _("Award listing"), "contact": _("Advertising contact"),
    "founding": _("Founder credit"),
    "teaches_at": _("Teaches at"),
    "instructs_course": _("Course instructor"),
    "offers_course": _("Offers course"),
    "network_member": _("Promo network member"),
    "high_risk_promo": _("High-risk / investigated promotion"),
    "affiliated_with": _("Corporate affiliation"),
}
RISK_LABELS = {
    "none": _("No risk flag"),
    "watch": _("Watchlist"),
    "elevated": _("Elevated scrutiny"),
    "high_risk": _("High-risk / financial controversy"),
    "investigated": _("Investigated entity"),
}
PREVIEW_BASES = {"post": _("Creator post"), "publisher": _("Publisher listing"),
                 "document": _("Primary document"), "report": _("Reported listing")}
PREVIEW_RECORD_STATUSES = {
    "candidate": _("Candidate"),
    "accepted": _("Automatically accepted"),
    "reviewed": _("Reviewed"),
    "rejected": _("Rejected"),
}
PREVIEW_SOURCE_STATES = {
    "unchecked": _("Unchecked"), "available": _("Available"), "ok": _("Available"),
    "changed": _("Changed · review needed"), "unavailable": _("Unavailable"),
    "blocked": _("Access blocked"), "rate_limited": _("Rate limited"),
    "redirected": _("Redirect · manual check"), "error": _("Check failed"),
    "fetch_error": _("Check failed"), "manual_check": _("Manual check"),
}
PREDICATE_LABELS = {
    "promoted": _("promoted"), "commercial_engagement": _("commercial engagement with"),
    "product_of_brand": _("product of"), "operated_by": _("operated by"),
    "represents": _("represents"), "provides_campaign_services": _("campaign services for"),
    "owns_equity_in": _("documented equity in"), "sponsors_media": _("sponsors media"),
    "public_ad_contract": _("advertising contract with"),
}


def local_creator_preview_available(request):
    return settings.CREATOR_PREVIEW and request.META.get("REMOTE_ADDR") in {"127.0.0.1", "::1"}


def creator_preview_available(request):
    return settings.HOSTED_CREATOR_PREVIEW or local_creator_preview_available(request)


def admin_dashboard_authorized(request):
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
    return {"locale": locale, "html_lang": LANGUAGES[locale][0], "languages": LANGUAGES, "t": LABELS,
            "route_name": route,
            "creator_preview_available": creator_preview_available(request),
            "local_creator_preview_available": local_creator_preview_available(request),
            "admin_dashboard_authorized": admin_dashboard_authorized(request),
            "search_params": [(key, value) for key in request.GET if key not in {"q", "cursor", "selected"} for value in request.GET.getlist(key)]}


def set_locale(request, locale):
    if locale not in LANGUAGES:
        raise Http404
    request.locale = locale
    translation.activate(locale)
