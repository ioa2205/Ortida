"""Local synthetic staff sign-in and access to drafts."""

from datetime import timedelta

from django import forms
from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext, gettext_lazy
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST
from django_otp import verify_token
from django_otp.plugins.otp_totp.models import TOTPDevice

from ortida.domain.taxonomy import SENIOR_PREDICATES

from .i18n import set_locale
from .models import AssertionRevision, AuditEvent, EditorialMembership
from .services import submit_revision


def local_staff(request, locale):
    if (not settings.DEBUG or settings.ON_RAILWAY or settings.ORTIDA_MODE != "synthetic"
            or settings.DATABASES["default"].get("HOST") not in {None, "", "localhost", "127.0.0.1", "::1"}
            or request.META.get("REMOTE_ADDR") not in {"127.0.0.1", "::1"}):
        raise Http404
    set_locale(request, locale)


def editorial_membership(user):
    if user.is_authenticated:
        return (EditorialMembership.objects.filter(user_id=user.pk, user__is_active=True)
                .filter(Q(can_prepare=True) | Q(can_review=True) | Q(can_senior_review=True) | Q(can_restrict=True))
                .first())
    return None


class StaffAuthenticationForm(AuthenticationForm):
    error_messages = {**AuthenticationForm.error_messages,
                      "invalid_login": gettext_lazy("Check your username, password and authenticator code.")}
    otp_token = forms.RegexField(
        regex=r"\A[0-9]{6}\Z", min_length=6, max_length=6, label=gettext_lazy("Authenticator code"),
        widget=forms.TextInput(attrs={"autocomplete": "one-time-code", "inputmode": "numeric"}),
    )

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if editorial_membership(user) is None:
            raise self.get_invalid_login_error()

    def clean(self):
        data = super().clean()
        user = self.get_user()
        token = data.get("otp_token")
        if user is None or token is None:
            return data
        devices = list(TOTPDevice.objects.filter(user=user, confirmed=True, digits=6).order_by("pk")[:2])
        if len(devices) != 1:
            raise self.get_invalid_login_error()
        verified = verify_token(user, devices[0].persistent_id, token)
        if verified is None or not verified.confirmed:
            raise self.get_invalid_login_error()
        user.otp_device = verified
        return data


class StaffLogin(LoginView):
    authentication_form = StaffAuthenticationForm
    template_name = "staff_login.html"

    def dispatch(self, request, *args, **kwargs):
        local_staff(request, kwargs["locale"])
        return super().dispatch(request, *args, **kwargs)

    def get_success_url(self):
        return reverse("staff_home", kwargs={"locale": self.kwargs["locale"]})

    def form_valid(self, form):
        response = super().form_valid(form)
        self.request.session.cycle_key()
        self.request.session.set_expiry(timezone.now() + timedelta(hours=1))
        user = form.get_user()
        AuditEvent.objects.create(actor=user, action="staff_sign_in", target=str(user.pk))
        return response


def staff_drafts(request, locale):
    local_staff(request, locale)
    user = request.user
    membership = editorial_membership(user) if user.is_authenticated and user.is_verified() else None
    if membership is None:
        return None, None

    allowed = Q(pk__in=[])
    if membership.can_prepare:
        allowed |= Q(author_id=user.pk)
    if membership.can_review:
        allowed |= Q(submitted_at__isnull=False)
    if membership.can_senior_review:
        allowed |= Q(submitted_at__isnull=False, predicate__in=SENIOR_PREDICATES)
    return membership, (AssertionRevision.objects.filter(allowed, published_at__isnull=True,
                                                         assertion__restricted=False, is_synthetic=True)
                        .select_related("assertion", "subject", "object"))


@never_cache
@require_GET
def staff_home(request, locale):
    _, drafts = staff_drafts(request, locale)
    if drafts is None:
        return redirect("staff_login", locale=locale)
    return render(request, "staff_drafts.html", {"drafts": drafts.order_by("-created_at", "pk")[:30]})


@never_cache
@require_GET
def staff_draft(request, locale, revision_id):
    membership, drafts = staff_drafts(request, locale)
    if drafts is None:
        raise Http404
    draft = get_object_or_404(drafts, pk=revision_id)
    AuditEvent.objects.create(actor=request.user, action="staff_read_draft", target=str(draft.pk))
    can_submit = membership.can_prepare and draft.author_id == request.user.pk and draft.submitted_at is None
    return render(request, "staff_drafts.html", {"draft": draft, "can_submit": can_submit})


@never_cache
@require_POST
def staff_submit(request, locale, revision_id):
    membership, drafts = staff_drafts(request, locale)
    if drafts is None or not membership.can_prepare:
        raise Http404
    draft = get_object_or_404(drafts, pk=revision_id, author_id=request.user.pk, submitted_at__isnull=True)
    try:
        with transaction.atomic():
            submit_revision(draft.pk, request.user)
            AuditEvent.objects.create(actor=request.user, action="staff_submit_draft", target=str(draft.pk))
    except ValidationError:
        return HttpResponseBadRequest(gettext("This draft needs complete evidence before submission."))
    return redirect("staff_draft", locale=locale, revision_id=draft.pk)


@never_cache
@require_POST
def staff_logout(request, locale):
    local_staff(request, locale)
    logout(request)
    return redirect("staff_login", locale=locale)
