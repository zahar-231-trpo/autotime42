from enum import StrEnum

from flask_login import UserMixin
from sqlalchemy import CheckConstraint, Index, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from werkzeug.security import check_password_hash, generate_password_hash

from app import db


class UserRole(StrEnum):
    CLIENT = "client"
    MANAGER = "manager"
    ADMIN = "admin"


class AppointmentStatus(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(150), nullable=False)
    username = db.Column(db.String(80), nullable=False, unique=True)
    email = db.Column(db.String(254), nullable=False, unique=True, index=True)
    phone = db.Column(db.String(32), unique=True)
    avatar_filename = db.Column(db.String(255))
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default=UserRole.CLIENT.value)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("role IN ('client', 'manager', 'admin')", name="ck_users_role"),
        CheckConstraint("length(username) BETWEEN 3 AND 80", name="ck_users_username_length"),
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password, method="pbkdf2:sha256")

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def has_role(self, *roles: UserRole | str) -> bool:
        allowed = {str(role.value if isinstance(role, UserRole) else role) for role in roles}
        if self.role == UserRole.ADMIN.value:
            return True
        return self.role in allowed


class ServiceCategory(db.Model):
    __tablename__ = "service_categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    slug = db.Column(db.String(120), nullable=False, unique=True)
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    services = db.relationship("Service", back_populates="category")


class Service(db.Model):
    __tablename__ = "services"

    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.ForeignKey("service_categories.id", ondelete="RESTRICT"), nullable=False)
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    default_duration_minutes = db.Column(db.Integer, nullable=False, default=60)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    __table_args__ = (
        CheckConstraint("default_duration_minutes > 0", name="ck_services_duration_positive"),
        UniqueConstraint("category_id", "name", name="uq_services_category_name"),
    )

    category = db.relationship("ServiceCategory", back_populates="services")
    offers = db.relationship("ServiceOffer", back_populates="service", cascade="all, delete-orphan")


class AutoService(db.Model):
    __tablename__ = "auto_services"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False, index=True)
    description = db.Column(db.Text)
    address = db.Column(db.String(255), nullable=False)
    city = db.Column(db.String(120), nullable=False, index=True)
    phone = db.Column(db.String(32))
    email = db.Column(db.String(254))
    latitude = db.Column(db.Numeric(9, 6))
    longitude = db.Column(db.Numeric(9, 6))
    rating = db.Column(db.Numeric(2, 1), nullable=False, default=0)
    photo_url = db.Column(db.String(500))
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        CheckConstraint("rating >= 0 AND rating <= 5", name="ck_auto_services_rating"),
        CheckConstraint("latitude IS NULL OR latitude BETWEEN -90 AND 90", name="ck_auto_services_latitude"),
        CheckConstraint("longitude IS NULL OR longitude BETWEEN -180 AND 180", name="ck_auto_services_longitude"),
    )

    offers = db.relationship("ServiceOffer", back_populates="auto_service", cascade="all, delete-orphan")
    schedules = db.relationship("WorkSchedule", back_populates="auto_service", cascade="all, delete-orphan")
    manager_links = db.relationship("ServiceManager", back_populates="auto_service", cascade="all, delete-orphan")


class ServiceManager(db.Model):
    __tablename__ = "service_managers"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    auto_service_id = db.Column(db.ForeignKey("auto_services.id", ondelete="CASCADE"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (UniqueConstraint("user_id", "auto_service_id", name="uq_service_managers_user_service"),)

    user = db.relationship("User")
    auto_service = db.relationship("AutoService", back_populates="manager_links")


class ServiceOffer(db.Model):
    __tablename__ = "service_offers"

    id = db.Column(db.Integer, primary_key=True)
    auto_service_id = db.Column(db.ForeignKey("auto_services.id", ondelete="CASCADE"), nullable=False)
    service_id = db.Column(db.ForeignKey("services.id", ondelete="RESTRICT"), nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    duration_minutes = db.Column(db.Integer, nullable=False)
    is_available = db.Column(db.Boolean, nullable=False, default=True)

    __table_args__ = (
        UniqueConstraint("auto_service_id", "service_id", name="uq_service_offers_service"),
        CheckConstraint("price >= 0", name="ck_service_offers_price_nonnegative"),
        CheckConstraint("duration_minutes > 0", name="ck_service_offers_duration_positive"),
    )

    auto_service = db.relationship("AutoService", back_populates="offers")
    service = db.relationship("Service", back_populates="offers")
    appointments = db.relationship("Appointment", back_populates="offer")


class WorkSchedule(db.Model):
    __tablename__ = "work_schedules"

    id = db.Column(db.Integer, primary_key=True)
    auto_service_id = db.Column(db.ForeignKey("auto_services.id", ondelete="CASCADE"), nullable=False)
    day_of_week = db.Column(db.SmallInteger, nullable=False)  # Monday = 0
    open_time = db.Column(db.Time)
    close_time = db.Column(db.Time)
    is_working = db.Column(db.Boolean, nullable=False, default=True)

    __table_args__ = (
        UniqueConstraint("auto_service_id", "day_of_week", name="uq_work_schedules_service_day"),
        CheckConstraint("day_of_week BETWEEN 0 AND 6", name="ck_work_schedules_day"),
        CheckConstraint(
            "(is_working = false) OR (open_time IS NOT NULL AND close_time IS NOT NULL AND open_time < close_time)",
            name="ck_work_schedules_hours",
        ),
    )

    auto_service = db.relationship("AutoService", back_populates="schedules")


class Appointment(db.Model):
    __tablename__ = "appointments"

    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    auto_service_id = db.Column(db.ForeignKey("auto_services.id", ondelete="RESTRICT"), nullable=False)
    service_offer_id = db.Column(db.ForeignKey("service_offers.id", ondelete="RESTRICT"), nullable=False)
    start_at = db.Column(db.DateTime(timezone=True), nullable=False)
    end_at = db.Column(db.DateTime(timezone=True), nullable=False)
    status = db.Column(db.String(20), nullable=False, default=AppointmentStatus.PENDING.value, index=True)
    client_comment = db.Column(db.Text)
    manager_comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("end_at > start_at", name="ck_appointments_positive_interval"),
        CheckConstraint(
            "status IN ('pending', 'confirmed', 'completed', 'cancelled', 'rejected')",
            name="ck_appointments_status",
        ),
        ExcludeConstraint(
            ("auto_service_id", "="),
            (func.tstzrange(start_at, end_at, text("'[)'")), "&&"),
            where=text("status IN ('pending', 'confirmed')"),
            using="gist",
            name="ex_appointments_service_time_overlap",
        ),
        Index("ix_appointments_start_at", "start_at"),
    )

    client = db.relationship("User")
    auto_service = db.relationship("AutoService")
    offer = db.relationship("ServiceOffer", back_populates="appointments")
    review = db.relationship("Review", back_populates="appointment", uselist=False, cascade="all, delete-orphan")
    notifications = db.relationship("Notification", back_populates="appointment", cascade="all, delete-orphan")


class Review(db.Model):
    __tablename__ = "reviews"

    id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(db.ForeignKey("appointments.id", ondelete="CASCADE"), nullable=False, unique=True)
    rating = db.Column(db.SmallInteger, nullable=False)
    comment = db.Column(db.Text)
    is_visible = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 5", name="ck_reviews_rating"),)

    appointment = db.relationship("Appointment", back_populates="review")


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    appointment_id = db.Column(db.ForeignKey("appointments.id", ondelete="SET NULL"))
    title = db.Column(db.String(160), nullable=False)
    body = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=func.now())

    user = db.relationship("User")
    appointment = db.relationship("Appointment", back_populates="notifications")

