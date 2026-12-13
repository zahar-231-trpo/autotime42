from flask_wtf import FlaskForm
from wtforms import DateField, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Length, Optional


class BookingForm(FlaskForm):
    visit_date = DateField("Дата", validators=[DataRequired()], format="%Y-%m-%d")
    visit_time = SelectField("Время начала", validators=[DataRequired()], choices=[])
    client_comment = StringField("Комментарий для автосервиса", validators=[Optional(), Length(max=1000)])
    submit = SubmitField("Подтвердить запись")
