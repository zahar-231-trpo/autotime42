from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

from flask import abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload
from werkzeug.utils import secure_filename

from app import db
from app.account import bp
from app.account.forms import ProfileForm, ReviewForm
from app.auth.decorators import roles_required
from app.booking.services import local_now, validate_slot
from app.models import (
    Appointment,
    AppointmentStatus,
    AutoService,
    Notification,
    Review,
    ServiceManager,
    ServiceOffer,
    UserRole,
    WorkSchedule,
)
from app.notifications import create_notification


STATUS_LABELS = {
    AppointmentStatus.PENDING.value: "Ожидает подтверждения",
    AppointmentStatus.CONFIRMED.value: "Подтверждена",
    AppointmentStatus.COMPLETED.value: "Выполнена",
    AppointmentStatus.CANCELLED.value: "Отменена",
    AppointmentStatus.REJECTED.value: "Отклонена",
}


def _client_appointments():
    return (
        select(Appointment)
        .where(Appointment.client_id == current_user.id)
        .options(
            joinedload(Appointment.auto_service),
            joinedload(Appointment.offer).joinedload(ServiceOffer.service),
            joinedload(Appointment.review),
        )
        .order_by(Appointment.start_at.desc())
    )


@bp.get("/account")
@login_required
def dashboard():
    if current_user.has_role(UserRole.MANAGER.value):
        return redirect(url_for("account.manager_dashboard"))
    appointments = db.session.scalars(_client_appointments()).unique().all()
    notifications = db.session.scalars(
        select(Notification)
        .where(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(5)
    ).all()
    return render_template(
        "account/dashboard.html",
        appointments=appointments,
        notifications=notifications,
        status_labels=STATUS_LABELS,
        review_form=ReviewForm(),
    )


@bp.route("/account/profile", methods=["GET", "POST"])
@login_required
def profile():
    form = ProfileForm(obj=current_user)
    if form.validate_on_submit():
        avatar_file = form.avatar.data
        new_avatar = None
        old_avatar = current_user.avatar_filename
        if avatar_file and avatar_file.filename:
            extension = Path(secure_filename(avatar_file.filename)).suffix.lower()
            allowed_types = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
            if extension not in allowed_types or avatar_file.mimetype not in allowed_types.values():
                form.avatar.errors.append("Загрузите изображение JPG, PNG или WebP.")
                return render_template("account/profile.html", form=form)

            avatar_dir = Path(current_app.static_folder) / "uploads" / "avatars"
            avatar_dir.mkdir(parents=True, exist_ok=True)
            new_avatar = f"{uuid4().hex}{extension}"
            avatar_file.save(avatar_dir / new_avatar)
            current_user.avatar_filename = new_avatar
        current_user.full_name = form.full_name.data.strip()
        current_user.phone = form.phone.data.strip() or None
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            if new_avatar:
                (Path(current_app.static_folder) / "uploads" / "avatars" / new_avatar).unlink(missing_ok=True)
            flash("Этот номер телефона уже используется.", "error")
        else:
            if new_avatar and old_avatar:
                old_path = Path(current_app.static_folder) / "uploads" / "avatars" / Path(old_avatar).name
                old_path.unlink(missing_ok=True)
            flash("Профиль обновлён.", "success")
            return redirect(url_for("account.dashboard"))
    return render_template("account/profile.html", form=form)


@bp.post("/account/appointments/<int:appointment_id>/cancel")
@roles_required(UserRole.CLIENT.value)
def cancel_appointment(appointment_id):
    appointment = db.session.get(Appointment, appointment_id)
    if not appointment or appointment.client_id != current_user.id:
        abort(404)
    if appointment.status not in (AppointmentStatus.PENDING.value, AppointmentStatus.CONFIRMED.value):
        flash("Эту запись уже нельзя отменить.", "error")
    else:
        now = datetime.now(ZoneInfo(current_app.config.get("APP_TIMEZONE", "Asia/Krasnoyarsk")))
        if appointment.start_at - now < timedelta(hours=24):
            flash("Запись можно отменить не позднее чем за 24 часа до визита.", "error")
        else:
            appointment.status = AppointmentStatus.CANCELLED.value
            manager_ids = db.session.scalars(
                select(ServiceManager.user_id).where(
                    ServiceManager.auto_service_id == appointment.auto_service_id
                )
            ).all()
            for manager_id in manager_ids:
                create_notification(manager_id, "Запись отменена", f"Клиент отменил запись №{appointment.id}.", appointment.id)
            db.session.commit()
            flash("Запись отменена.", "success")
    return redirect(url_for("account.dashboard"))


@bp.post("/account/appointments/<int:appointment_id>/review")
@roles_required(UserRole.CLIENT.value)
def save_review(appointment_id):
    appointment = db.session.get(Appointment, appointment_id)
    if not appointment or appointment.client_id != current_user.id:
        abort(404)
    form = ReviewForm()
    if not form.validate_on_submit():
        flash("Проверьте оценку и текст отзыва.", "error")
        return redirect(url_for("account.dashboard"))
    if appointment.status != AppointmentStatus.COMPLETED.value:
        abort(403)
    review = db.session.scalar(select(Review).where(Review.appointment_id == appointment.id))
    if review:
        review.rating = form.rating.data
        review.comment = (form.comment.data or "").strip() or None
    else:
        db.session.add(
            Review(
                appointment_id=appointment.id,
                rating=form.rating.data,
                comment=(form.comment.data or "").strip() or None,
            )
        )
    db.session.flush()
    _refresh_service_rating(appointment.auto_service_id)
    db.session.commit()
    flash("Отзыв сохранён.", "success")
    return redirect(url_for("account.dashboard"))


@bp.post("/account/appointments/<int:appointment_id>/review/delete")
@roles_required(UserRole.CLIENT.value)
def delete_review(appointment_id):
    appointment = db.session.get(Appointment, appointment_id)
    if not appointment or appointment.client_id != current_user.id:
        abort(404)
    if appointment.review:
        db.session.delete(appointment.review)
        db.session.flush()
        _refresh_service_rating(appointment.auto_service_id)
        db.session.commit()
        flash("Ваш отзыв удалён.", "success")
    return redirect(url_for("account.dashboard"))


def _refresh_service_rating(auto_service_id):
    average = db.session.scalar(
        select(func.avg(Review.rating))
        .join(Appointment, Appointment.id == Review.appointment_id)
        .where(Appointment.auto_service_id == auto_service_id, Review.is_visible.is_(True))
    )
    auto_service = db.session.get(AutoService, auto_service_id)
    if auto_service:
        auto_service.rating = round(float(average or 0), 1)


def _manager_can_access(appointment):
    if current_user.role == UserRole.ADMIN.value:
        return True
    return db.session.scalar(
        select(ServiceManager.id).where(
            ServiceManager.user_id == current_user.id,
            ServiceManager.auto_service_id == appointment.auto_service_id,
        )
    ) is not None


@bp.get("/manager")
@roles_required(UserRole.MANAGER.value)
def manager_dashboard():
    try:
        selected_date = date.fromisoformat(request.args.get("date", local_now().date().isoformat()))
    except ValueError:
        selected_date = local_now().date()
    view = request.args.get("view", "day")
    if view not in ("day", "week"):
        view = "day"
    first_day = selected_date if view == "day" else selected_date - timedelta(days=selected_date.weekday())
    last_day = first_day + timedelta(days=1 if view == "day" else 7)
    zone = ZoneInfo(current_app.config.get("APP_TIMEZONE", "Asia/Krasnoyarsk"))
    start_at = datetime.combine(first_day, time.min, tzinfo=zone)
    end_at = datetime.combine(last_day, time.min, tzinfo=zone)
    query = select(Appointment).where(Appointment.start_at >= start_at, Appointment.start_at < end_at)
    if current_user.role != UserRole.ADMIN.value:
        query = query.where(
            Appointment.auto_service.has(
                AutoService.manager_links.any(ServiceManager.user_id == current_user.id)
            )
        )
    appointments = db.session.scalars(
        query.options(
            joinedload(Appointment.client),
            joinedload(Appointment.auto_service),
            joinedload(Appointment.offer).joinedload(ServiceOffer.service),
        ).order_by(Appointment.start_at)
    ).unique().all()
    service_query = select(AutoService).options(
        joinedload(AutoService.schedules),
        joinedload(AutoService.offers).joinedload(ServiceOffer.service),
    )
    if current_user.role != UserRole.ADMIN.value:
        service_query = service_query.where(
            AutoService.manager_links.any(ServiceManager.user_id == current_user.id)
        )
    managed_services = db.session.scalars(service_query).unique().all()
    return render_template(
        "account/manager.html",
        appointments=appointments,
        selected_date=selected_date,
        view=view,
        status_labels=STATUS_LABELS,
        managed_services=managed_services,
        weekdays=["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"],
    )


@bp.post("/manager/services/<int:auto_service_id>/schedule")
@roles_required(UserRole.MANAGER.value)
def update_schedule(auto_service_id):
    auto_service = db.session.get(AutoService, auto_service_id)
    if not auto_service:
        abort(404)
    if current_user.role != UserRole.ADMIN.value and not db.session.scalar(
        select(ServiceManager.id).where(
            ServiceManager.user_id == current_user.id,
            ServiceManager.auto_service_id == auto_service_id,
        )
    ):
        abort(403)
    try:
        day = int(request.form.get("day_of_week", "-1"))
        is_working = request.form.get("is_working") == "1"
        open_time = time.fromisoformat(request.form.get("open_time", "")) if is_working else None
        close_time = time.fromisoformat(request.form.get("close_time", "")) if is_working else None
    except ValueError:
        flash("Укажите корректные часы работы.", "error")
        return redirect(url_for("account.manager_dashboard"))
    if day not in range(7) or (is_working and (not open_time or not close_time or open_time >= close_time)):
        flash("Время закрытия должно быть позже времени открытия.", "error")
        return redirect(url_for("account.manager_dashboard"))
    schedule = db.session.scalar(
        select(WorkSchedule).where(
            WorkSchedule.auto_service_id == auto_service_id,
            WorkSchedule.day_of_week == day,
        )
    )
    if not schedule:
        schedule = WorkSchedule(auto_service_id=auto_service_id, day_of_week=day)
        db.session.add(schedule)
    schedule.is_working = is_working
    schedule.open_time = open_time
    schedule.close_time = close_time
    db.session.commit()
    flash("График работы сохранён.", "success")
    return redirect(url_for("account.manager_dashboard"))


@bp.post("/manager/services/<int:auto_service_id>/offers/<int:offer_id>")
@roles_required(UserRole.MANAGER.value)
def update_offer(auto_service_id, offer_id):
    if current_user.role != UserRole.ADMIN.value and not db.session.scalar(
        select(ServiceManager.id).where(
            ServiceManager.user_id == current_user.id,
            ServiceManager.auto_service_id == auto_service_id,
        )
    ):
        abort(403)
    offer = db.session.get(ServiceOffer, offer_id)
    if not offer or offer.auto_service_id != auto_service_id:
        abort(404)
    try:
        price = Decimal(request.form.get("price", ""))
        duration = int(request.form.get("duration_minutes", ""))
    except (InvalidOperation, ValueError):
        flash("Проверьте цену и длительность услуги.", "error")
        return redirect(url_for("account.manager_dashboard"))
    if not price.is_finite() or price < 0 or duration < 5 or duration > 1440:
        flash("Цена должна быть неотрицательной, длительность — от 5 минут до 24 часов.", "error")
        return redirect(url_for("account.manager_dashboard"))
    offer.price = price
    offer.duration_minutes = duration
    offer.is_available = request.form.get("is_available") == "1"
    db.session.commit()
    flash("Услуга и цена обновлены.", "success")
    return redirect(url_for("account.manager_dashboard"))


@bp.post("/manager/appointments/<int:appointment_id>")
@roles_required(UserRole.MANAGER.value)
def manage_appointment(appointment_id):
    appointment = db.session.get(Appointment, appointment_id)
    if not appointment:
        abort(404)
    if not _manager_can_access(appointment):
        abort(403)
    action = request.form.get("action", "")
    if action == "status":
        status = request.form.get("status", "")
        transitions = {
            AppointmentStatus.PENDING.value: {
                AppointmentStatus.CONFIRMED.value,
                AppointmentStatus.CANCELLED.value,
                AppointmentStatus.REJECTED.value,
            },
            AppointmentStatus.CONFIRMED.value: {
                AppointmentStatus.COMPLETED.value,
                AppointmentStatus.CANCELLED.value,
            },
        }
        if status not in transitions.get(appointment.status, set()):
            abort(400)
        if status == AppointmentStatus.COMPLETED.value and appointment.end_at > local_now():
            flash("Отметить визит выполненным можно после времени окончания.", "error")
            return redirect(url_for("account.manager_dashboard"))
        appointment.status = status
        create_notification(
            appointment.client_id,
            "Статус записи изменён",
            f"Запись №{appointment.id}: {STATUS_LABELS[status].lower()}.",
            appointment.id,
        )
    elif action == "reschedule":
        if appointment.status not in (AppointmentStatus.PENDING.value, AppointmentStatus.CONFIRMED.value):
            abort(400)
        try:
            new_date = date.fromisoformat(request.form.get("visit_date", ""))
            new_time = time.fromisoformat(request.form.get("visit_time", ""))
        except ValueError:
            flash("Укажите корректные дату и время переноса.", "error")
            return redirect(url_for("account.manager_dashboard"))
        offer = db.session.get(ServiceOffer, appointment.service_offer_id)
        auto_service = db.session.get(AutoService, appointment.auto_service_id)
        new_start, new_end, error = validate_slot(
            auto_service,
            offer,
            new_date,
            new_time,
            exclude_appointment_id=appointment.id,
        )
        if error:
            flash(error, "error")
            return redirect(url_for("account.manager_dashboard"))
        appointment.start_at = new_start
        appointment.end_at = new_end
        if appointment.status == AppointmentStatus.PENDING.value:
            appointment.status = AppointmentStatus.CONFIRMED.value
        create_notification(
            appointment.client_id,
            "Запись перенесена",
            f"Автосервис перенёс запись №{appointment.id}.",
            appointment.id,
        )
    else:
        abort(400)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("Не удалось сохранить: временной слот уже занят.", "error")
    else:
        flash("Изменения записи сохранены.", "success")
    return redirect(url_for("account.manager_dashboard"))


@bp.get("/notifications")
@login_required
def notifications():
    items = db.session.scalars(
        select(Notification)
        .where(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(100)
    ).all()
    return render_template("account/notifications.html", notifications=items)


@bp.post("/notifications/<int:notification_id>/read")
@login_required
def mark_notification_read(notification_id):
    notification = db.session.get(Notification, notification_id)
    if not notification or notification.user_id != current_user.id:
        abort(404)
    notification.is_read = True
    db.session.commit()
    return redirect(url_for("account.notifications"))
