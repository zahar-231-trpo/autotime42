from flask import current_app, render_template, request
from sqlalchemy import and_, or_
from sqlalchemy.orm import joinedload, selectinload

from app import db
from app.main import bp
from app.models import Appointment, AutoService, Review, Service, ServiceCategory, ServiceOffer, User


def _active_services():
    return (
        db.select(Service)
        .join(ServiceCategory)
        .where(Service.is_active.is_(True), ServiceCategory.is_active.is_(True))
        .order_by(Service.name)
    )


@bp.get("/")
def index():
    services = db.session.scalars(_active_services()).all()
    return render_template(
        "main/index.html",
        services=services,
        map_api_key=current_app.config.get("YANDEX_MAPS_API_KEY", ""),
    )


@bp.get("/catalog")
def catalog():
    search = request.args.get("q", "", type=str).strip()[:100]
    city = request.args.get("city", "", type=str).strip()[:100]
    service_id = request.args.get("service", "", type=str).strip()

    query = db.select(AutoService).where(AutoService.is_active.is_(True))
    if search:
        pattern = f"%{search}%"
        query = query.where(AutoService.name.ilike(pattern))
    if city:
        pattern = f"%{city}%"
        query = query.where(or_(AutoService.city.ilike(pattern), AutoService.address.ilike(pattern)))
    if service_id.isdigit():
        query = query.where(
            AutoService.offers.any(
                and_(
                    ServiceOffer.service_id == int(service_id),
                    ServiceOffer.is_available.is_(True),
                )
            )
        )

    query = query.options(
        selectinload(AutoService.offers)
        .joinedload(ServiceOffer.service)
        .joinedload(Service.category)
    ).order_by(AutoService.rating.desc(), AutoService.name)

    auto_services = db.session.scalars(query).unique().all()
    service_options = db.session.scalars(_active_services()).all()
    reviews_by_service = {item.id: [] for item in auto_services}
    if reviews_by_service:
        review_rows = db.session.execute(
            db.select(Review, User.full_name, Appointment.auto_service_id)
            .join(Appointment, Appointment.id == Review.appointment_id)
            .join(User, User.id == Appointment.client_id)
            .where(
                Appointment.auto_service_id.in_(reviews_by_service),
                Appointment.status == "completed",
                Review.is_visible.is_(True),
            )
            .order_by(Review.created_at.desc())
        ).all()
        for review, reviewer_name, service_id in review_rows:
            if len(reviews_by_service[service_id]) < 2:
                reviews_by_service[service_id].append((review, reviewer_name))
    map_points = [
        {
            "name": item.name,
            "address": item.address,
            "city": item.city,
            "latitude": float(item.latitude),
            "longitude": float(item.longitude),
            "url": f"#service-{item.id}",
        }
        for item in auto_services
        if item.latitude is not None and item.longitude is not None
    ]
    return render_template(
        "main/catalog.html",
        auto_services=auto_services,
        reviews_by_service=reviews_by_service,
        services=service_options,
        search=search,
        city=city,
        selected_service=service_id,
        map_points=map_points,
        map_api_key=current_app.config.get("YANDEX_MAPS_API_KEY", ""),
    )


@bp.get("/help")
def help_page():
    return render_template("main/help.html")
