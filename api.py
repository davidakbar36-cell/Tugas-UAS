from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from models import db, User, KategoriLari, Reservasi

api = Blueprint("api", __name__, url_prefix="/api")

@api.post("/login")
def api_login():
    data = request.get_json(silent=True) or {}
    user = db.session.execute(
        db.select(User).filter_by(email=data.get("email", ""))
    ).scalar_one_or_none()

    if not user or not user.check_password(data.get("password", "")):
        return jsonify(error="Unauthorized", message="Email atau password salah"), 401

    token = create_access_token(
        identity=str(user.id),
        additional_claims={"role": user.role, "nama": user.nama}
    )
    return jsonify(access_token=token), 200

@api.get("/kategori")
def api_daftar_kategori():
    q = request.args.get("q", "")
    stmt = db.select(KategoriLari).order_by(KategoriLari.jarak_km)
    if q:
        stmt = stmt.where(KategoriLari.nama_kategori.ilike(f"%{q}%"))
    items = db.session.execute(stmt).scalars().all()
    return jsonify([item.to_dict() for item in items]), 200

@api.post("/reservasi")
@jwt_required()
def api_buat_reservasi():
    user_id = int(get_jwt_identity())
    data = request.get_json(silent=True) or {}
    kategori_id = data.get("kategori_id")
    ukuran = data.get("ukuran_jersey", "M")

    kategori = db.session.get(KategoriLari, kategori_id)
    if not kategori:
        return jsonify(error="Not Found", message="Kategori tidak ditemukan"), 404
    if kategori.kuota <= 0:
        return jsonify(error="Bad Request", message="Kuota tiket sudah habis"), 400

    kategori.kuota -= 1
    pesanan = Reservasi(user_id=user_id, kategori_id=kategori.id, ukuran_jersey=ukuran)
    db.session.add(pesanan)
    db.session.commit()
    return jsonify(pesanan.to_dict()), 201