from django.urls import path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from ortida.core import admin_dashboard, api, review_queue, views

urlpatterns = [
    path("", views.home, name="root"),
    path("healthz", views.health, name="health"),
    path("robots.txt", views.robots_txt, name="robots_txt"),
    path("sitemap.xml", views.sitemap_xml, name="sitemap_xml"),
    # Dynamic Open Graph PNG cards (Telegram & social sharing)
    path("og/home/<str:locale>.png", views.og_home_image, name="og_home"),
    path("og/record/<str:locale>/<slug:slug>.png", views.og_record_image, name="og_record"),
    path("og/creator/<str:locale>/<slug:slug>.png", views.og_creator_image, name="og_creator"),
    path("og/brand/<str:locale>/<slug:slug>.png", views.og_brand_image, name="og_brand"),
    # Public Read API (real reviewed records)
    path("api/schema", SpectacularAPIView.as_view(permission_classes=[]), name="schema"),
    path("api/docs", SpectacularSwaggerView.as_view(url_name="schema", permission_classes=[]), name="api-docs"),
    path("api/v1/records", api.records_list, name="api_records"),
    path("api/v1/records/<slug:slug>", api.record_detail, name="api_record_detail"),
    path("api/v1/creators", api.creators_list, name="api_creators"),
    path("api/v1/brands", api.brands_list, name="api_brands"),
    path("api/v1/offers", api.offers_list, name="api_offers"),
    path("api/v1/changes", api.changes_list, name="api_changes"),
    path("api/v1/admin/metrics", admin_dashboard.admin_metrics_api, name="admin_metrics_api"),
    path("api/v1/analytics/event", admin_dashboard.analytics_event_api, name="analytics_event_api"),
    # Localized public pages
    path("<str:locale>/", views.locale_home, name="locale_home"),
    path("<str:locale>/index", views.creator_index, name="creator_index"),
    path("<str:locale>/creators/<slug:slug>", views.creator_detail, name="creator"),
    path("<str:locale>/brands/<slug:slug>", views.brand_detail, name="brand"),
    path("<str:locale>/records", views.records_ledger, name="records"),
    path("<str:locale>/records.csv", views.records_csv, name="records_csv"),
    path("<str:locale>/records.json", views.records_json, name="records_json"),
    path("<str:locale>/records/<slug:slug>", views.record_detail, name="record"),
    path("<str:locale>/offers", views.offers_index, name="offers"),
    path("<str:locale>/changes", views.changes_index, name="changes"),
    path("<str:locale>/compare", views.compare_view, name="compare"),
    path("<str:locale>/submit", views.submit_tip, name="submit_tip"),
    path("<str:locale>/map", views.creator_map, name="creator_map"),
    path("<str:locale>/coverage", views.coverage, name="coverage"),
    path("<str:locale>/coverage/accounts", views.creator_account_coverage, name="creator_account_coverage"),
    path("<str:locale>/methodology", views.methodology, name="methodology"),
    # Staff dashboard & unified review workspace
    path("<str:locale>/admin-dashboard", admin_dashboard.admin_dashboard, name="admin_dashboard"),
    path("<str:locale>/admin-dashboard/sign-in", admin_dashboard.admin_login, name="admin_login"),
    path("<str:locale>/admin-dashboard/review", review_queue.review_queue_view, name="admin_review"),
    path("<str:locale>/admin-dashboard/sign-out", admin_dashboard.admin_logout, name="admin_logout"),
    # Legacy 301 redirects so existing shared links stay valid
    path("<str:locale>/organizations/<slug:slug>", views.legacy_organization_redirect, name="creator_organization"),
    path("<str:locale>/connections", views.legacy_connections_redirect, name="creator_connections"),
    path("<str:locale>/connections.csv", views.records_csv, name="creator_connections_csv"),
    path("<str:locale>/connections/<slug:slug>", views.legacy_connection_redirect, name="creator_connection"),
    path("<str:locale>/creators", views.legacy_creators_redirect, name="creators"),
    path("<str:locale>/explore", views.legacy_explore_redirect, name="explore"),
]
