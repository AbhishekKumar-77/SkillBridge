"""Safe Markdown rendering filter for AI Study Notes."""
import html
import markdown
from django import template
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter(name="render_markdown")
def render_markdown(value: str) -> str:
    """Escape raw HTML first, then convert Markdown (tables, fenced code, lists) to HTML."""
    if not value:
        return ""
    escaped = html.escape(value)
    rendered = markdown.markdown(
        escaped,
        extensions=["fenced_code", "tables", "nl2br"],
    )
    return mark_safe(rendered)
