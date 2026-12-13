from flask_wtf import FlaskForm
from wtforms import BooleanField, DecimalField, HiddenField, IntegerField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Email, Length, NumberRange, Optional, Regexp


class AutoServiceForm(FlaskForm):
    item_id = HiddenField()
    name = StringField("Название", validators=[DataRequired(), Length(max=200)])
    description = TextAreaField("Описание", validators=[Optional(), Length(max=5000)])
    address = StringField("Адрес", validators=[DataRequired(), Length(max=255)])
    city = StringField("Город", validators=[DataRequired(), Length(max=120)])
    phone = StringField("Телефон", validators=[Optional(), Length(max=32)])
    email = StringField("Почта СТО", validators=[Optional(), Email(), Length(max=254)])
    latitude = DecimalField("Широта", places=6, validators=[Optional()])
    longitude = DecimalField("Долгота", places=6, validators=[Optional()])
    photo_url = StringField("Ссылка на фото", validators=[Optional(), Length(max=500)])
    submit = SubmitField("Сохранить СТО")


class CategoryForm(FlaskForm):
    item_id = HiddenField()
    name = StringField("Название категории", validators=[DataRequired(), Length(max=100)])
    slug = StringField("Код категории", validators=[DataRequired(), Length(max=120), Regexp(r"^[a-z0-9-]+$")])
    description = TextAreaField("Описание", validators=[Optional(), Length(max=2000)])
    submit = SubmitField("Сохранить категорию")


class ServiceForm(FlaskForm):
    item_id = HiddenField()
    category_id = SelectField("Категория", coerce=int, validators=[DataRequired()])
    name = StringField("Название услуги", validators=[DataRequired(), Length(max=150)])
    description = TextAreaField("Описание", validators=[Optional(), Length(max=3000)])
    default_duration_minutes = IntegerField("Длительность по умолчанию, минут", validators=[DataRequired(), NumberRange(min=5, max=1440)])
    submit = SubmitField("Сохранить услугу")


class OfferForm(FlaskForm):
    item_id = HiddenField()
    auto_service_id = SelectField("Автосервис", coerce=int, validators=[DataRequired()])
    service_id = SelectField("Услуга", coerce=int, validators=[DataRequired()])
    price = DecimalField("Цена, ₽", places=2, validators=[DataRequired(), NumberRange(min=0)])
    duration_minutes = IntegerField("Длительность, минут", validators=[DataRequired(), NumberRange(min=5, max=1440)])
    is_available = BooleanField("Доступна для записи", default=True)
    submit = SubmitField("Сохранить предложение")


class UserAdminForm(FlaskForm):
    user_id = HiddenField(validators=[DataRequired()])
    role = SelectField("Роль", choices=[("client", "Клиент"), ("manager", "Менеджер СТО"), ("admin", "Администратор")])
    auto_service_id = SelectField("СТО менеджера", coerce=int, choices=[], validators=[Optional()])
    is_active = BooleanField("Аккаунт активен")
    submit = SubmitField("Сохранить пользователя")
