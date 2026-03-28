"""
Template filters for entry content. US #12: CommonMark rendering.
"""
import bleach
from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

try:
    import markdown
except ImportError:  # pragma: no cover - fallback only used in under-provisioned envs
    markdown = None

register = template.Library()

# Tags allowed in rendered markdown (sanitized to prevent XSS)
MARKDOWN_ALLOWED_TAGS = [
    "p", "br", "strong", "em", "u", "ol", "ul", "li",
    "h1", "h2", "h3", "h4", "h5", "h6", "a", "code", "pre",
    "blockquote", "hr", "img",
]
MARKDOWN_ALLOWED_ATTRIBUTES = {
    "a": ["href", "title"],
    "img": ["src", "alt", "title"],
}


@register.filter
def markdown_to_html(value):
    """
    Convert CommonMark/markdown to HTML. Sanitizes output to prevent XSS.
    Use for entry content when contentType is text/markdown.
    """
    if not value:
        return ""
    if markdown is None:
        html = escape(str(value)).replace("\n", "<br>")
    else:
        html = markdown.markdown(
            str(value),
            extensions=["nl2br"],
        )
    return mark_safe(
        bleach.clean(
            html,
            tags=MARKDOWN_ALLOWED_TAGS,
            attributes=MARKDOWN_ALLOWED_ATTRIBUTES,
            strip=True,
        )
    )
