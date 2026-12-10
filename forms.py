from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, IntegerField, SelectField, SubmitField
from wtforms.validators import DataRequired, Email, Length, NumberRange

class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Login")

class RegisterForm(FlaskForm):
    nama = StringField("Nama Lengkap", validators=[DataRequired(), Length(min=3, max=100)])
    email = StringField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=6)])
    submit = SubmitField("Daftar Akun")

class KategoriForm(FlaskForm):
    nama_kategori = StringField("Nama Kategori", validators=[DataRequired(), Length(min=3, max=100)])
    jarak_km = IntegerField("Jarak (KM)", validators=[DataRequired(), NumberRange(min=1, max=100)])
    harga = IntegerField("Harga Tiket (Rp)", validators=[DataRequired(), NumberRange(min=1000)])
    kuota = IntegerField("Kuota Peserta", validators=[DataRequired(), NumberRange(min=1)])
    submit = SubmitField("Simpan Kategori")

class ReservasiForm(FlaskForm):
    kategori_id = SelectField("Pilih Kategori Lari", coerce=int, validators=[DataRequired()])
    ukuran_jersey = SelectField("Ukuran Jersey", choices=[
        ("S", "Small (S)"),
        ("M", "Medium (M)"),
        ("L", "Large (L)"),
        ("XL", "Extra Large (XL)")
    ], validators=[DataRequired()])
    submit = SubmitField("Pesan Tiket Sekarang")