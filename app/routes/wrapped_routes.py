from flask import Blueprint, current_app

from ..models import db
from ..wrapped import build_wrapped_stats


wrapped_bp = Blueprint("wrapped", __name__)


def _render_public_template(template, **context):
    """Render standalone pages without the private application's context processors."""
    return current_app.jinja_env.get_template(template).render(**context)


@wrapped_bp.get("/wrapped2026")
def wrapped_2026():
    """Show a public, aggregate-only retrospective for the current food bank."""
    organization = current_app.config.get("SETTINGS", {}).get("name", {}).get("value", "")
    return _render_public_template(
        "wrapped2026.html",
        stats=build_wrapped_stats(),
        organization=organization.strip() or "Eure Tiertafel",
    )


@wrapped_bp.after_request
def set_wrapped_headers(response):
    """Avoid stale public totals and prevent referrer and embedding leaks."""
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@wrapped_bp.errorhandler(Exception)
def wrapped_unavailable(error):
    """Keep public database failures free of tracebacks and internal details."""
    current_app.logger.exception("Public yearly retrospective unavailable")
    try:
        db.session.rollback()
    except Exception:
        current_app.logger.exception("Public retrospective database rollback failed")
    return _render_public_template("wrapped2026_unavailable.html"), 503
