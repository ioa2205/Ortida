from django import template

from ortida.core.i18n import LABELS

register = template.Library()


@register.simple_tag(takes_context=True)
def query_url(context, **changes):
    query = context["request"].GET.copy()
    query.pop("cursor", None)
    for key, value in changes.items():
        if value is None:
            query.pop(key, None)
        else:
            query[key] = str(value)
    return "?" + query.urlencode()


@register.filter
def label(value):
    return LABELS.get(value, value)


@register.simple_tag(takes_context=True)
def locale_url(context, locale, canonical=False):
    request = context["request"]
    parts = request.path.split("/", 2)
    path = f"/{locale}/{parts[2]}" if len(parts) == 3 and parts[1] in {"uz", "ru", "en"} else f"/{locale}/explore"
    query = request.GET.copy()
    if "locale" in query:
        query["locale"] = locale
    return path + ("?" + query.urlencode() if query and not canonical else "")
