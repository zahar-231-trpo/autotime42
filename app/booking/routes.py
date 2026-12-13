from datetime import date, time

from flask import abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app import db
from app.auth.decorators import roles_required
from app.booking import bp
from app.booking.forms import BookingForm
from app.booking.services import available_booking_times, local_now, validate_slot
from app.models import Appointment, AutoService, ServiceManager, ServiceOffer, UserRole
from app.notifications import create_notification


@bp.route("/<int:offer_id>", methods=["GET", "POST"])
@roles_required(UserRole.CLIENT.value)
def create(offer_id):
    offer = db.session.get(ServiceOffer, offer_id)
    if not offer:
        abort(404)
    auto_service = db.session.get(AutoService, offer.auto_service_id)
    if not auto_service or not auto_service.is_active or not offer.is_available:
        abort(404)
    form = BookingForm()
    selected_date = None
    raw_date = request.values.get("visit_date", "")
    try:
        selected_date = date.fromisoformat(raw_date) if raw_date else None
    except ValueError:
        selected_date = None
    if request.method == "GET" and selected_date:
        form.visit_date.data = selected_date
    slots = available_booking_times(auto_service, offer, selected_date) if selected_date else []
    form.visit_time.choices = [(slot, slot) for slot in slots]
    if not slots:
        form.visit_time.choices = [("", "Сначала выберите дату")]
    if form.validate_on_submit():
        start_at, end_at, error = validate_slot(
            auto_service,
            offer,
            form.visit_date.data,
            time.fromisoformat(form.visit_time.data),
        )
        if error:
            flash(error, "error")
        else:
            appointment = Appointment(
                client_id=current_user.id,
                auto_service_id=auto_service.id,
                service_offer_id=offer.id,
                start_at=start_at,
                end_at=end_at,
                client_comment=(form.client_comment.data or "").strip() or None,
            )
            db.session.add(appointment)
            try:
                db.session.flush()
                manager_ids = db.session.scalars(
                    select(ServiceManager.user_id).where(ServiceManager.auto_service_id == auto_service.id)
                ).all()
                for manager_id in manager_ids:
                    create_notification(
                        manager_id,
                        "Новая запись",
                        f"{current_user.full_name} записался в «{auto_service.name}».",
                        appointment.id,
                    )
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("Это время только что заняли. Выберите другой слот.", "error")
            else:
                flash("Запись создана и ожидает подтверждения автосервиса.", "success")
                return redirect(url_for("account.dashboard"))
    return render_template(
        "booking/create.html",
        form=form,
        offer=offer,
        auto_service=auto_service,
        today=local_now().date().isoformat(),
        slots_url=url_for("booking.available_slots", offer_id=offer.id),
    )


@bp.get("/<int:offer_id>/slots")
@roles_required(UserRole.CLIENT.value)
def available_slots(offer_id):
    offer = db.session.get(ServiceOffer, offer_id)
    if not offer or not offer.is_available:
        abort(404)
    auto_service = db.session.get(AutoService, offer.auto_service_id)
    if not auto_service or not auto_service.is_active:
        abort(404)
    try:
        visit_date = date.fromisoformat(request.args.get("date", ""))
    except ValueError:
        return jsonify({"slots": []})
    return jsonify({"slots": available_booking_times(auto_service, offer, visit_date)})
