"""Migrasi data lokal SQLite (instance/event_lari.db) ke PostgreSQL/Supabase."""

from datetime import datetime
from pathlib import Path
import sqlite3

from flask import Flask
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from config import Config
from models import KategoriLari, Reservasi, User, db

SQLITE_PATH = Path("instance/event_lari.db")


def _parse_datetime(value):
    if isinstance(value, str):
        return datetime.fromisoformat(value)
    return value


def _read_sqlite_rows(sqlite_path: Path):
    conn = sqlite3.connect(sqlite_path)
    conn.row_factory = sqlite3.Row
    try:
        users = [dict(r) for r in conn.execute("SELECT * FROM users ORDER BY id")]
        kategori = [dict(r) for r in conn.execute("SELECT * FROM kategori_lari ORDER BY id")]
        reservasi = [dict(r) for r in conn.execute("SELECT * FROM reservasi ORDER BY id")]
        return users, kategori, reservasi
    finally:
        conn.close()


def _sync_postgres_sequence(table_name: str):
    seq_sql = text(
        "SELECT setval(pg_get_serial_sequence(:tbl, 'id'), "
        "COALESCE((SELECT MAX(id) FROM " + table_name + "), 1), "
        "(SELECT EXISTS(SELECT 1 FROM " + table_name + ")))"
    )
    db.session.execute(seq_sql, {"tbl": f"public.{table_name}"})


def migrate_data(target_app: Flask, sqlite_path: Path = SQLITE_PATH):
    """Copy users, kategori_lari, and reservasi idempotently into target database."""
    users, kategori, reservasi = _read_sqlite_rows(sqlite_path)

    with target_app.app_context():
        db.create_all()

        user_id_map = {}
        existing_user_ids = {row[0] for row in db.session.execute(db.select(User.id)).all()}
        for row in users:
            existing = db.session.execute(
                db.select(User).filter_by(email=row["email"])
            ).scalar_one_or_none()
            if existing:
                user_id_map[row["id"]] = existing.id
                continue
            new_user = User(
                nama=row["nama"],
                email=row["email"],
                password_hash=row["password_hash"],
                role=row["role"],
            )
            if row["id"] not in existing_user_ids:
                new_user.id = row["id"]
                existing_user_ids.add(row["id"])
            db.session.add(new_user)
            db.session.flush()
            user_id_map[row["id"]] = new_user.id

        kat_id_map = {}
        existing_kat_ids = {row[0] for row in db.session.execute(db.select(KategoriLari.id)).all()}
        for row in kategori:
            existing = db.session.execute(
                db.select(KategoriLari).filter_by(nama_kategori=row["nama_kategori"])
            ).scalar_one_or_none()
            if existing:
                kat_id_map[row["id"]] = existing.id
                continue
            new_kat = KategoriLari(
                nama_kategori=row["nama_kategori"],
                jarak_km=row["jarak_km"],
                harga=row["harga"],
                kuota=row["kuota"],
            )
            if row["id"] not in existing_kat_ids:
                new_kat.id = row["id"]
                existing_kat_ids.add(row["id"])
            db.session.add(new_kat)
            db.session.flush()
            kat_id_map[row["id"]] = new_kat.id

        existing_res_ids = {row[0] for row in db.session.execute(db.select(Reservasi.id)).all()}
        inserted_res = 0
        for row in reservasi:
            if row["id"] in existing_res_ids:
                continue
            new_res = Reservasi(
                id=row["id"],
                user_id=user_id_map[row["user_id"]],
                kategori_id=kat_id_map[row["kategori_id"]],
                ukuran_jersey=row["ukuran_jersey"],
                nomor_bib=row["nomor_bib"],
                status_bayar=row["status_bayar"],
                tanggal_pesan=_parse_datetime(row["tanggal_pesan"]),
            )
            db.session.add(new_res)
            existing_res_ids.add(row["id"])
            inserted_res += 1

        db.session.flush()
        if db.engine.dialect.name == "postgresql":
            for tbl in ("users", "kategori_lari", "reservasi"):
                _sync_postgres_sequence(tbl)

        db.session.commit()
        return len(user_id_map), len(kat_id_map), inserted_res


def main():
    if not Config.SQLALCHEMY_DATABASE_URI.startswith("postgresql"):
        raise SystemExit("DATABASE_URL di .env harus mengarah ke PostgreSQL/Supabase.")
    if not SQLITE_PATH.exists():
        raise SystemExit(f"Database lokal tidak ditemukan: {SQLITE_PATH}")

    target_app = Flask(__name__)
    target_app.config.from_object(Config)
    db.init_app(target_app)

    try:
        total_users, total_kat, inserted_res = migrate_data(target_app)
    except OperationalError as exc:
        msg = str(exc.orig or exc)
        if "password authentication failed" in msg:
            hint = (
                "\nTips: Password database tidak cocok. Reset lewat Supabase Dashboard -> "
                "Project Settings -> Database -> Reset database password, lalu update DATABASE_URL di .env."
            )
        elif "getaddrinfo failed" in msg:
            hint = (
                "\nTips: Jika memakai 'db.<project>.supabase.co' (IPv6-only), ubah Method di Supabase Connect "
                "menjadi 'Session pooler' (port 5432) atau 'Transaction pooler' (port 6543)."
            )
        else:
            hint = ""
        raise SystemExit(f"Gagal terhubung ke PostgreSQL/Supabase: {msg}{hint}") from exc

    print(
        f"Migrasi selesai: {total_users} user dipetakan, "
        f"{total_kat} kategori dipetakan, {inserted_res} reservasi baru ditambahkan."
    )


if __name__ == "__main__":
    main()
