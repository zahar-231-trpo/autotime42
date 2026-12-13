from flask import Flask, render_template
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_wtf.csrf import CSRFProtect
from flask_sqlalchemy import SQLAlchemy

from config import Config

db = SQLAlchemy()
migrate = Migrate()
csrf = CSRFProtect()
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Войдите, чтобы продолжить."
login_manager.login_message_category = "info"


def create_app(config_object=Config):
    app = Flask(__name__)
    app.config.from_object(config_object)

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    login_manager.init_app(app)

    from app.auth import bp as auth_bp
    from app.account import bp as account_bp
    from app.booking import bp as booking_bp
    from app.admin import bp as admin_bp

    from app import models
    from app.main import bp as main_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(account_bp)
    app.register_blueprint(booking_bp)
    app.register_blueprint(admin_bp)

    import click
    from sqlalchemy import func, select
    from app.models import AutoService, ServiceManager, User

    @app.cli.command("set-user-role")
    @click.argument("username")
    @click.argument("role", type=click.Choice(["client", "manager", "admin"]))
    @click.option("--service-id", type=int, help="Required when assigning the manager role.")
    def set_user_role(username, role, service_id):
        user = db.session.scalar(select(User).where(func.lower(User.username) == username.lower()))
        if not user:
            raise click.ClickException("User not found.")
        if role == "manager":
            if not service_id:
                raise click.ClickException("Pass --service-id to assign a manager to an auto service.")
            auto_service = db.session.get(AutoService, service_id)
            if not auto_service:
                raise click.ClickException("Auto service not found.")
            link = db.session.scalar(
                select(ServiceManager).where(
                    ServiceManager.user_id == user.id,
                    ServiceManager.auto_service_id == service_id,
                )
            )
            if not link:
                db.session.add(ServiceManager(user_id=user.id, auto_service_id=service_id))
        elif service_id:
            raise click.ClickException("--service-id can only be used with the manager role.")
        if role != "manager":
            db.session.query(ServiceManager).filter_by(user_id=user.id).delete()
        user.role = role
        db.session.commit()
        click.echo(f"Updated {user.username}: role={role}.")

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(_error):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    return app


from app import models as _models


@login_manager.user_loader
def load_user(user_id):
    from app.models import User

    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None
