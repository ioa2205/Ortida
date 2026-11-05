from django.urls import path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from ortida.core import api, staff, views

urlpatterns = [
    path("", views.home),
    path("healthz", views.health, name="health"),
    path("api/schema", SpectacularAPIView.as_view(permission_classes=[]), name="schema"),
    path("api/docs", SpectacularSwaggerView.as_view(url_name="schema", permission_classes=[]), name="api-docs"),
    path("api/v1/assertions", api.assertions),
    path("api/v1/assertions/<uuid:assertion_id>", api.assertion_detail),
    path("api/v1/graph", api.graph),
    path("<str:locale>/", views.locale_home),
    path("<str:locale>/explore", views.explore, name="explore"),
    path("<str:locale>/map", views.creator_map, name="creator_map"),
    path("<str:locale>/index", views.creator_index, name="creator_index"),
    path("<str:locale>/organizations/<slug:slug>", views.creator_organization, name="creator_organization"),
    path("<str:locale>/connections", views.creator_connections, name="creator_connections"),
    path("<str:locale>/creators", views.creators, name="creators"),
    path("<str:locale>/creators/<slug:slug>", views.creator_detail, name="creator"),
    path("<str:locale>/connections/<slug:slug>", views.creator_connection, name="creator_connection"),
    path("<str:locale>/entities/<uuid:entity_id>", views.entity_detail, name="entity"),
    path("<str:locale>/records/<uuid:assertion_id>", views.record_detail, name="record"),
    path("<str:locale>/records/<uuid:assertion_id>/revisions/<int:number>", views.record_detail, name="revision"),
    path("<str:locale>/records/<uuid:assertion_id>/correct", views.correction, name="correction"),
    path("<str:locale>/sources/<uuid:source_id>", views.source_detail, name="source"),
    path("<str:locale>/coverage", views.coverage, name="coverage"),
    path("<str:locale>/coverage/accounts", views.creator_account_coverage, name="creator_account_coverage"),
    path("<str:locale>/coverage/leads", views.creator_content_leads, name="creator_content_leads"),
    path("<str:locale>/methodology", views.methodology, name="methodology"),
    path("<str:locale>/requests/<uuid:case_id>", views.receipt, name="receipt"),
    path("<str:locale>/staff", staff.staff_home, name="staff_home"),
    path("<str:locale>/staff/sign-in", staff.StaffLogin.as_view(), name="staff_login"),
    path("<str:locale>/staff/sign-out", staff.staff_logout, name="staff_logout"),
    path("<str:locale>/staff/drafts/<uuid:revision_id>", staff.staff_draft, name="staff_draft"),
    path("<str:locale>/staff/drafts/<uuid:revision_id>/submit", staff.staff_submit, name="staff_submit"),
]
