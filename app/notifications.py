from app import db
from app.models import Notification


def create_notification(user_id, title, body, appointment_id=None):
    db.session.add(
        Notification(
            user_id=user_id,
            appointment_id=appointment_id,
            title=title,
            body=body,
        )
    )
