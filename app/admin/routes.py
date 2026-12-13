from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app import db
from app.admin import bp
from app.admin.forms import AutoServiceForm, CategoryForm, OfferForm, ServiceForm, UserAdminForm
from app.auth.decorators import roles_required
from app.models import Appointment, AutoService, Review, Service, ServiceCategory, ServiceManager, ServiceOffer, User, UserRole


@bp.get("/")
@roles_required(UserRole.ADMIN.value)
def dashboard():
    auto_services = db.session.scalars(
        select(AutoService).options(joinedload(AutoService.offers).joinedload(ServiceOffer.service)).order_by(AutoService.name)
    ).unique().all()
    categories = db.session.scalars(select(ServiceCategory).order_by(ServiceCategory.name)).all()
    services = db.session.scalars(
        select(Service).options(joinedload(Service.category)).order_by(Service.name)
    ).unique().all()
    offers = db.session.scalars(
        select(ServiceOffer)
        .options(joinedload(ServiceOffer.auto_service), joinedload(ServiceOffer.service))
        .order_by(ServiceOffer.auto_service_id, ServiceOffer.service_id)
    ).unique().all()
    users = db.session.scalars(select(User).order_by(User.created_at.desc())).all()
    manager_service_ids = {}
    for user_id, service_id in db.session.execute(
        select(ServiceManager.user_id, ServiceManager.auto_service_id).order_by(ServiceManager.id)
    ).all():
        manager_service_ids.setdefault(user_id, service_id)
    reviews = db.session.scalars(
        select(Review)
        .options(
            joinedload(Review.appointment).joinedload(Appointment.client),
            joinedload(Review.appointment).joinedload(Appointment.auto_service),
        )
        .order_by(Review.created_at.desc())
        .limit(100)
    ).unique().all()

    service_form = ServiceForm()
    service_form.category_id.choices = [(item.id, item.name) for item in categories]
    offer_form = OfferForm()
    offer_form.auto_service_id.choices = [(item.id, item.name) for item in auto_services]
    offer_form.service_id.choices = [(item.id, item.name) for item in services]
    return render_template(
        "admin/dashboard.html",
        auto_services=auto_services,
        categories=categories,
        services=services,
        offers=offers,
        users=users,
        manager_service_ids=manager_service_ids,
        reviews=reviews,
        auto_service_form=AutoServiceForm(),
        category_form=CategoryForm(),
        service_form=service_form,
        offer_form=offer_form,
        user_form=UserAdminForm(),
    )


@bp.post("/auto-services")
@roles_required(UserRole.ADMIN.value)
def save_auto_service():
    form = AutoServiceForm()
    if not form.validate_on_submit():
        flash("Проверьте поля автосервиса.", "error")
        return redirect(url_for("admin.dashboard"))
    item = db.session.get(AutoService, int(form.item_id.data)) if form.item_id.data else None
    if form.item_id.data and not item:
        abort(404)
    item = item or AutoService()
    for field in ("name", "description", "address", "city", "phone", "email", "latitude", "longitude", "photo_url"):
        value = getattr(form, field).data
        setattr(item, field, value.strip() if isinstance(value, str) and field not in ("description",) else value)
    db.session.add(item)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("Не удалось сохранить автосервис. Проверьте данные.", "error")
    else:
        flash("Автосервис сохранён.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.post("/auto-services/<int:item_id>/toggle")
@roles_required(UserRole.ADMIN.value)
def toggle_auto_service(item_id):
    item = db.session.get(AutoService, item_id)
    if not item:
        abort(404)
    item.is_active = not item.is_active
    db.session.commit()
    flash("Статус автосервиса изменён.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.post("/categories")
@roles_required(UserRole.ADMIN.value)
def save_category():
    form = CategoryForm()
    if not form.validate_on_submit():
        flash("Проверьте название и код категории.", "error")
        return redirect(url_for("admin.dashboard"))
    item = db.session.get(ServiceCategory, int(form.item_id.data)) if form.item_id.data else None
    if form.item_id.data and not item:
        abort(404)
    item = item or ServiceCategory()
    item.name = form.name.data.strip()
    item.slug = form.slug.data.strip().lower()
    item.description = (form.description.data or "").strip() or None
    db.session.add(item)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("Категория с таким названием или кодом уже существует.", "error")
    else:
        flash("Категория сохранена.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.post("/categories/<int:item_id>/toggle")
@roles_required(UserRole.ADMIN.value)
def toggle_category(item_id):
    item = db.session.get(ServiceCategory, item_id)
    if not item:
        abort(404)
    item.is_active = not item.is_active
    db.session.commit()
    flash("Статус категории изменён.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.post("/services")
@roles_required(UserRole.ADMIN.value)
def save_service():
    form = ServiceForm()
    form.category_id.choices = [(item.id, item.name) for item in db.session.scalars(select(ServiceCategory)).all()]
    if not form.validate_on_submit():
        flash("Проверьте поля услуги.", "error")
        return redirect(url_for("admin.dashboard"))
    item = db.session.get(Service, int(form.item_id.data)) if form.item_id.data else None
    if form.item_id.data and not item:
        abort(404)
    item = item or Service()
    item.category_id = form.category_id.data
    item.name = form.name.data.strip()
    item.description = (form.description.data or "").strip() or None
    item.default_duration_minutes = form.default_duration_minutes.data
    db.session.add(item)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("Такая услуга уже есть в этой категории.", "error")
    else:
        flash("Услуга сохранена.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.post("/services/<int:item_id>/toggle")
@roles_required(UserRole.ADMIN.value)
def toggle_service(item_id):
    item = db.session.get(Service, item_id)
    if not item:
        abort(404)
    item.is_active = not item.is_active
    db.session.commit()
    flash("Статус услуги изменён.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.post("/offers")
@roles_required(UserRole.ADMIN.value)
def save_offer():
    form = OfferForm()
    form.auto_service_id.choices = [(item.id, item.name) for item in db.session.scalars(select(AutoService)).all()]
    form.service_id.choices = [(item.id, item.name) for item in db.session.scalars(select(Service)).all()]
    if not form.validate_on_submit():
        flash("Проверьте автосервис, услугу, цену и длительность.", "error")
        return redirect(url_for("admin.dashboard"))
    item = db.session.get(ServiceOffer, int(form.item_id.data)) if form.item_id.data else None
    if form.item_id.data and not item:
        abort(404)
    item = item or ServiceOffer()
    item.auto_service_id = form.auto_service_id.data
    item.service_id = form.service_id.data
    item.price = form.price.data
    item.duration_minutes = form.duration_minutes.data
    item.is_available = form.is_available.data
    db.session.add(item)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("Для этого автосервиса такая услуга уже добавлена.", "error")
    else:
        flash("Предложение сохранено.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.post("/users/<int:user_id>")
@roles_required(UserRole.ADMIN.value)
def update_user(user_id):
    form = UserAdminForm()
    form.auto_service_id.choices = [(0, "Не назначать")] + [
        (item.id, item.name) for item in db.session.scalars(select(AutoService)).all()
    ]
    if not form.validate_on_submit() or int(form.user_id.data) != user_id:
        flash("Проверьте роль пользователя и назначение автосервиса.", "error")
        return redirect(url_for("admin.dashboard"))
    user = db.session.get(User, user_id)
    if not user:
        abort(404)
    if user.id == current_user.id and not form.is_active.data:
        flash("Нельзя заблокировать свой аккаунт.", "error")
        return redirect(url_for("admin.dashboard"))
    if user.id == current_user.id and form.role.data != user.role:
        flash("Нельзя изменить собственную роль администратора.", "error")
        return redirect(url_for("admin.dashboard"))
    if form.role.data == UserRole.MANAGER.value and not form.auto_service_id.data:
        flash("Для менеджера выберите автосервис.", "error")
        return redirect(url_for("admin.dashboard"))
    user.role = form.role.data
    user.is_active = form.is_active.data
    if user.role == UserRole.MANAGER.value:
        service_id = form.auto_service_id.data
        db.session.query(ServiceManager).filter_by(user_id=user.id).delete()
        link = db.session.scalar(
            select(ServiceManager).where(
                ServiceManager.user_id == user.id,
                ServiceManager.auto_service_id == service_id,
            )
        )
        if not link:
            db.session.add(ServiceManager(user_id=user.id, auto_service_id=service_id))
    else:
        db.session.query(ServiceManager).filter_by(user_id=user.id).delete()
    db.session.commit()
    flash("Пользователь обновлён.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.post("/reviews/<int:review_id>/visibility")
@roles_required(UserRole.ADMIN.value)
def toggle_review_visibility(review_id):
    review = db.session.get(Review, review_id)
    if not review:
        abort(404)
    review.is_visible = not review.is_visible
    appointment = review.appointment
    average = db.session.scalar(
        select(func.avg(Review.rating))
        .join(Appointment, Appointment.id == Review.appointment_id)
        .where(Review.is_visible.is_(True), Appointment.auto_service_id == appointment.auto_service_id)
    )
    auto_service = db.session.get(AutoService, appointment.auto_service_id)
    auto_service.rating = round(float(average or 0), 1)
    db.session.commit()
    flash("Видимость отзыва обновлена.", "success")
    return redirect(url_for("admin.dashboard"))
