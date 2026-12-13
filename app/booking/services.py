from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from flask import current_app
from sqlalchemy import select

from app import db
from app.models import Appointment, AppointmentStatus, AutoService, ServiceOffer, WorkSchedule


def local_now():
    return datetime.now(ZoneInfo(current_app.config.get("APP_TIMEZONE", "Asia/Krasnoyarsk")))


def validate_slot(auto_service, offer, visit_date, visit_time, exclude_appointment_id=None):
    if not auto_service.is_active or not offer.is_available:
        return None, None, "Эта услуга сейчас недоступна для записи."
    if offer.auto_service_id != auto_service.id:
        return None, None, "Услуга не относится к выбранному автосервису."
    start_at = datetime.combine(
        visit_date,
        visit_time,
        tzinfo=ZoneInfo(current_app.config.get("APP_TIMEZONE", "Asia/Krasnoyarsk")),
    )
    end_at = start_at + timedelta(minutes=offer.duration_minutes)
    if start_at <= local_now():
        return None, None, "Выберите дату и время в будущем."
    schedule = db.session.scalar(
        select(WorkSchedule).where(
            WorkSchedule.auto_service_id == auto_service.id,
            WorkSchedule.day_of_week == visit_date.weekday(),
        )
    )
    if not schedule or not schedule.is_working or not schedule.open_time or not schedule.close_time:
        return None, None, "Автосервис не работает в выбранный день."
    if visit_time < schedule.open_time or end_at.timetz().replace(tzinfo=None) > schedule.close_time:
        return None, None, "Выбранное время не входит в график автосервиса."

    query = select(Appointment.id).where(
        Appointment.auto_service_id == auto_service.id,
        Appointment.status.in_([AppointmentStatus.PENDING.value, AppointmentStatus.CONFIRMED.value]),
        Appointment.start_at < end_at,
        Appointment.end_at > start_at,
    )
    if exclude_appointment_id is not None:
        query = query.where(Appointment.id != exclude_appointment_id)
    if db.session.scalar(query):
        return None, None, "Это время уже занято. Выберите другой интервал."
    return start_at, end_at, None


def available_booking_times(auto_service, offer, visit_date):
    schedule = db.session.scalar(
        select(WorkSchedule).where(
            WorkSchedule.auto_service_id == auto_service.id,
            WorkSchedule.day_of_week == visit_date.weekday(),
        )
    )
    if not schedule or not schedule.is_working or not schedule.open_time or not schedule.close_time:
        return []
    zone = ZoneInfo(current_app.config.get("APP_TIMEZONE", "Asia/Krasnoyarsk"))
    window_start = datetime.combine(visit_date, schedule.open_time, tzinfo=zone)
    window_end = datetime.combine(visit_date, schedule.close_time, tzinfo=zone)
    conflicts = db.session.execute(
        select(Appointment.start_at, Appointment.end_at).where(
            Appointment.auto_service_id == auto_service.id,
            Appointment.status.in_([AppointmentStatus.PENDING.value, AppointmentStatus.CONFIRMED.value]),
            Appointment.start_at < window_end,
            Appointment.end_at > window_start,
        )
    ).all()
    duration = timedelta(minutes=offer.duration_minutes)
    candidate = window_start
    now = local_now()
    slots = []
    while candidate + duration <= window_end:
        end_at = candidate + duration
        if candidate > now and not any(start < end_at and finish > candidate for start, finish in conflicts):
            slots.append(candidate.strftime("%H:%M"))
        candidate += timedelta(minutes=30)
    return slots
