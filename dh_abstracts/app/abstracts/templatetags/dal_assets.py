from django import template
from django.conf import settings

register = template.Library()


@register.simple_tag
def dal_uses_bundled_assets():
    return getattr(settings, "DAL_BUNDLED_ASSETS", False)
