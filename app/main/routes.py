from flask import current_app, render_template

from app.main import bp


@bp.get("/")
def index():
    return render_template(
        "main/index.html",
        map_api_key=current_app.config.get("YANDEX_MAPS_API_KEY", ""),
    )


@bp.get("/help")
def help_page():
    return render_template("main/help.html")
