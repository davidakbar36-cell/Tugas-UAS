from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    nama = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), default="peserta")  # 'admin' atau 'peserta'

    reservasi = db.relationship("Reservasi", backref="peserta", lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class KategoriLari(db.Model):
    __tablename__ = "kategori_lari"
    id = db.Column(db.Integer, primary_key=True)
    nama_kategori = db.Column(db.String(100), nullable=False)  # Misal: 5K Fun Run
    jarak_km = db.Column(db.Integer, nullable=False)
    harga = db.Column(db.Integer, nullable=False)
    kuota = db.Column(db.Integer, default=100)

    reservasi = db.relationship("Reservasi", backref="kategori", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "nama_kategori": self.nama_kategori,
            "jarak_km": self.jarak_km,
            "harga": self.harga,
            "kuota": self.kuota,
        }

class Reservasi(db.Model):
    __tablename__ = "reservasi"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    kategori_id = db.Column(db.Integer, db.ForeignKey("kategori_lari.id"), nullable=False)
    ukuran_jersey = db.Column(db.String(5), nullable=False)
    nomor_bib = db.Column(db.String(20), nullable=True)
    status_bayar = db.Column(db.String(20), default="Menunggu")  # Menunggu, Lunas, Batal
    tanggal_pesan = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "peserta": self.peserta.nama if self.peserta else None,
            "kategori": self.kategori.nama_kategori if self.kategori else None,
            "ukuran_jersey": self.ukuran_jersey,
            "nomor_bib": self.nomor_bib,
            "status_bayar": self.status_bayar,
            "tanggal_pesan": self.tanggal_pesan.isoformat(),
        }