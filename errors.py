from flask import request, session, render_template, jsonify
from werkzeug.exceptions import HTTPException

# ── Error metadata ────────────────────────────────────────────────
ERROR_META = {
    403: {
        "title": "Access Denied",
        "message": "You don't have permission to perform this action or view this page.",
    },
    404: {
        "title": "Page Not Found",
        "message": "The page or resource you're looking for doesn't exist or has been moved.",
    },
    429: {
        "title": "Too Many Requests",
        "message": "You've made too many requests in a short period. Please wait a moment and try again.",
    },
    500: {
        "title": "Server Error",
        "message": "Something went wrong on our end. Please try again or contact support if the issue persists.",
    },
}

DEFAULT_META = {
    "title": "Unexpected Error",
    "message": "An unexpected error occurred. Please try again.",
}


def _wants_json():
    """True when the request expects a JSON response (API / fetch calls)."""
    return request.accept_mimetypes.best == "application/json" or \
           request.headers.get("X-Requested-With") == "XMLHttpRequest"


def _back_url():
    """Return the last safe URL from the session, or None."""
    return session.get("last_url")


def render_error(code: int):
    meta     = ERROR_META.get(code, DEFAULT_META)
    back_url = _back_url()

    if _wants_json():
        return jsonify({
            "error": meta["title"],
            "message": meta["message"],
            "code": code,
        }), code

    return render_template(
        "errors/error.html",
        error_code    = code,
        error_title   = meta["title"],
        error_message = meta["message"],
        back_url      = back_url,
    ), code


# ── Register handlers ─────────────────────────────────────────────
def register_error_handlers(app):

    @app.errorhandler(403)
    def forbidden(e):
        return render_error(403)

    @app.errorhandler(404)
    def not_found(e):
        return render_error(404)

    @app.errorhandler(429)
    def too_many_requests(e):
        return render_error(429)

    @app.errorhandler(500)
    def server_error(e):
        return render_error(500)

    @app.errorhandler(HTTPException)
    def generic_http(e):
        return render_error(e.code)

    # ── Track last visited URL for back button ────────────────────
    @app.before_request
    def track_last_url():
        # Only save real page navigations, skip static/api/error routes
        if not any([
            request.path.startswith("/static"),
            request.path.startswith("/api"),
            request.path.startswith("/verify"),
            request.method != "GET",
        ]):
            session["last_url"] = request.url