from urllib.parse import urlsplit

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from app import db
from app.auth import bp
from app.auth.forms import LoginForm, RegistrationForm
from app.models import User, UserRole


def _safe_next_url(value):
    if not value:
        return None
    parsed = urlsplit(value)
    if parsed.scheme or parsed.netloc or not value.startswith("/") or value.startswith("//"):
        return None
    return value


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("account.dashboard"))
    form = RegistrationForm()
    if form.validate_on_submit():
        username = form.username.data.strip().lower()
        email = form.email.data.strip().lower()
        duplicate = db.session.scalar(
            select(User.id).where(
                or_(func.lower(User.username) == username, func.lower(User.email) == email)
            )
        )
        if duplicate:
            flash("Пользователь с таким именем или почтой уже зарегистрирован.", "error")
        else:
            user = User(
                full_name=form.full_name.data.strip(),
                username=username,
                email=email,
                phone=form.phone.data.strip() or None,
                role=UserRole.CLIENT.value,
            )
            user.set_password(form.password.data)
            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("Имя, почта или телефон уже используются.", "error")
            else:
                login_user(user)
                flash("Аккаунт создан. Добро пожаловать!", "success")
                return redirect(url_for("account.dashboard"))
    return render_template("auth/register.html", form=form)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("account.dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        identifier = form.identifier.data.strip().lower()
        user = db.session.scalar(
            select(User).where(
                or_(func.lower(User.username) == identifier, func.lower(User.email) == identifier)
            )
        )
        if user and user.is_active and user.check_password(form.password.data):
            login_user(user, remember=form.remember.data)
            flash("Вы вошли в систему.", "success")
            return redirect(_safe_next_url(request.args.get("next")) or url_for("account.dashboard"))
        flash("Неверное имя пользователя, почта или пароль.", "error")
    return render_template("auth/login.html", form=form)


@bp.post("/logout")
def logout():
    if current_user.is_authenticated:
        logout_user()
    flash("Вы вышли из системы.", "info")
    return redirect(url_for("main.index"))
