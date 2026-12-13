from flask_wtf import FlaskForm
from wtforms import FileField, IntegerField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, NumberRange, Optional


class ProfileForm(FlaskForm):
    full_name = StringField("Фамилия и имя", validators=[DataRequired(), Length(max=150)])
    phone = StringField("Телефон", validators=[Optional(), Length(max=32)])
    avatar = FileField("Фото профиля")
    submit = SubmitField("Сохранить профиль")


class ReviewForm(FlaskForm):
    rating = IntegerField("Оценка", validators=[DataRequired(), NumberRange(min=1, max=5)])
    comment = TextAreaField("Отзыв", validators=[Optional(), Length(max=2000)])
    submit = SubmitField("Сохранить отзыв")
