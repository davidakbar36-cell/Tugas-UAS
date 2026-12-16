from functools import wraps
from flask import Flask, render_template, redirect, url_for, flash, session, request, abort, jsonify
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from werkzeug.exceptions import HTTPException

from config import Config
from models import db, User, KategoriLari, Reservasi
from forms import LoginForm, RegisterForm, KategoriForm, ReservasiForm
from api import api

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)
migrate = Migrate(app, db)
jwt = JWTManager(app)
app.register_blueprint(api)

# --- DECORATOR AUTENTIKASI & OTORISASI ---
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Silakan login terlebih dahulu.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper

def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if session.get("role") not in roles:
                abort(403)
            return f(*args, **kwargs)
        return wrapper
    return decorator

# --- INISIALISASI TABEL & DATA AWAL OTOMATIS ---
with app.app_context():
    db.create_all()
    if not db.session.execute(db.select(User).filter_by(email="admin@run.id")).scalar_one_or_none():
        admin = User(nama="Panitia Admin", email="admin@run.id", role="admin")
        admin.set_password("admin123")
        db.session.add(admin)

    if not db.session.execute(db.select(KategoriLari)).first():
        db.session.add_all([
            KategoriLari(nama_kategori="5K Fun Run", jarak_km=5, harga=150000, kuota=200),
            KategoriLari(nama_kategori="10K Race", jarak_km=10, harga=250000, kuota=150),
            KategoriLari(nama_kategori="21K Half Marathon", jarak_km=21, harga=400000, kuota=100),
        ])
    db.session.commit()

# --- ROUTE PUBLIK & PESERTA ---
@app.route("/")
def index():
    kategori = db.session.execute(db.select(KategoriLari).order_by(KategoriLari.jarak_km)).scalars().all()
    return render_template("index.html", kategori=kategori)

@app.route("/register", methods=["GET", "POST"])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        cek = db.session.execute(db.select(User).filter_by(email=form.email.data)).scalar_one_or_none()
        if cek:
            flash("Email sudah terdaftar!", "danger")
        else:
            user = User(nama=form.nama.data, email=form.email.data, role="peserta")
            user.set_password(form.password.data)
            db.session.add(user)
            db.session.commit()
            flash("Registrasi berhasil, silakan login.", "success")
            return redirect(url_for("login"))
    return render_template("register.html", form=form)

@app.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = db.session.execute(db.select(User).filter_by(email=form.email.data)).scalar_one_or_none()
        if user and user.check_password(form.password.data):
            session.clear()
            session["user_id"] = user.id
            session["nama"] = user.nama
            session["role"] = user.role
            flash(f"Selamat datang, {user.nama}!", "success")
            return redirect(url_for("admin_dashboard" if user.role == "admin" else "index"))
        flash("Email atau password salah.", "danger")
    return render_template("login.html", form=form)

@app.route("/logout")
def logout():
    session.clear()
    flash("Anda telah logout.", "info")
    return redirect(url_for("index"))

@app.route("/pesan", methods=["GET", "POST"])
@login_required
def pesan_tiket():
    form = ReservasiForm()
    semua_kategori = db.session.execute(db.select(KategoriLari)).scalars().all()
    form.kategori_id.choices = [(k.id, f"{k.nama_kategori} - Rp{k.harga:,} (Sisa: {k.kuota})") for k in semua_kategori]

    if form.validate_on_submit():
        kat = db.session.get(KategoriLari, form.kategori_id.data)
        if kat and kat.kuota > 0:
            kat.kuota -= 1
            res = Reservasi(
                user_id=session["user_id"],
                kategori_id=kat.id,
                ukuran_jersey=form.ukuran_jersey.data
            )
            db.session.add(res)
            db.session.commit()
            flash("Reservasi tiket berhasil! Silakan tunggu verifikasi panitia.", "success")
            return redirect(url_for("tiket_saya"))
        flash("Kuota kategori ini sudah habis.", "danger")
    return render_template("pesan.html", form=form)

@app.route("/tiket-saya")
@login_required
def tiket_saya():
    daftar = db.session.execute(
        db.select(Reservasi).filter_by(user_id=session["user_id"]).order_by(Reservasi.tanggal_pesan.desc())
    ).scalars().all()
    return render_template("tiket_saya.html", daftar=daftar)
@app.post("/tiket-saya/batal/<int:id>")
@login_required
def batal_tiket(id):
    res = db.get_or_404(Reservasi, id)

    if res.user_id != session["user_id"]:
        abort(403)

    
    if res.status_bayar != "Menunggu":
        flash("Tiket yang sudah lunas atau dibatalkan tidak dapat dibatalkan.", "warning")
        return redirect(url_for("tiket_saya"))

    res.status_bayar = "Batal"
    if res.kategori:
        res.kategori.kuota += 1

    db.session.commit()
    flash(f"Reservasi tiket #{res.id} berhasil dibatalkan dan kuota telah dikembalikan.", "info")
    return redirect(url_for("tiket_saya"))

# --- ROUTE DASHBOARD ADMIN ---
@app.route("/admin")
@login_required
@role_required("admin")
def admin_dashboard():
    total_peserta = db.session.query(User).filter_by(role="peserta").count()
    total_tiket = db.session.query(Reservasi).count()
    semua_reservasi = db.session.execute(db.select(Reservasi).order_by(Reservasi.tanggal_pesan.desc())).scalars().all()
    return render_template("admin/dashboard.html", total_peserta=total_peserta, total_tiket=total_tiket, reservasi=semua_reservasi)

@app.post("/admin/verifikasi/<int:id>")
@login_required
@role_required("admin")
def admin_verifikasi(id):
    res = db.get_or_404(Reservasi, id)
    if res.status_bayar == "Batal":
        flash(f"Tiket #{res.id} sudah dibatalkan peserta dan tidak bisa diverifikasi.", "warning")
        return redirect(url_for("admin_dashboard"))

    res.status_bayar = "Lunas"
    res.nomor_bib = f"RUN-{1000 + res.id}"
    db.session.commit()
    flash(f"Tiket #{res.id} diverifikasi. Nomor BIB: {res.nomor_bib}", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/kategori", methods=["GET", "POST"])
@login_required
@role_required("admin")
def admin_kategori():
    form = KategoriForm()
    if form.validate_on_submit():
        kat = KategoriLari(
            nama_kategori=form.nama_kategori.data,
            jarak_km=form.jarak_km.data,
            harga=form.harga.data,
            kuota=form.kuota.data
        )
        db.session.add(kat)
        db.session.commit()
        flash("Kategori lari berhasil ditambahkan.", "success")
        return redirect(url_for("admin_kategori"))
    daftar_kategori = db.session.execute(db.select(KategoriLari)).scalars().all()
    return render_template("admin/kategori.html", form=form, daftar_kategori=daftar_kategori)

# --- ERROR HANDLER JSON UNTUK API ---
@app.errorhandler(HTTPException)
def handle_http_error(e):
    if request.path.startswith("/api/"):
        return jsonify(error=e.name, message=e.description, status=e.code), e.code
    return e

if __name__ == "__main__":
    app.run(debug=True)