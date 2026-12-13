from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Optional, Regexp


class RegistrationForm(FlaskForm):
    full_name = StringField("Фамилия и имя", validators=[DataRequired(), Length(max=150)])
    username = StringField(
        "Имя пользователя",
        validators=[
            DataRequired(),
            Length(min=3, max=80),
            Regexp(r"^[A-Za-zА-Яа-яЁё0-9_]+$", message="Используйте буквы, цифры и подчёркивание."),
        ],
    )
    email = StringField("Электронная почта", validators=[DataRequired(), Email(), Length(max=254)])
    phone = StringField("Телефон", validators=[Optional(), Length(max=32)])
    password = PasswordField("Пароль", validators=[DataRequired(), Length(min=8, max=128)])
    confirm_password = PasswordField(
        "Повторите пароль",
        validators=[DataRequired(), EqualTo("password", message="Пароли не совпадают.")],
    )
    submit = SubmitField("Создать аккаунт")


class LoginForm(FlaskForm):
    identifier = StringField("Имя пользователя или почта", validators=[DataRequired(), Length(max=254)])
    password = PasswordField("Пароль", validators=[DataRequired()])
    remember = BooleanField("Запомнить меня")
    submit = SubmitField("Войти")
