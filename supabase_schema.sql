-- Skema database PostgreSQL untuk Supabase (sesuai models.py & app.py)
-- Jalankan isi file ini di Supabase Dashboard -> SQL Editor -> New Query -> Run

-- 1. Tabel users
CREATE TABLE IF NOT EXISTS public.users (
    id SERIAL PRIMARY KEY,
    nama VARCHAR(100) NOT NULL,
    email VARCHAR(120) NOT NULL UNIQUE,
    password_hash VARCHAR(256) NOT NULL,
    role VARCHAR(20) DEFAULT 'peserta'
);

-- 2. Tabel kategori_lari
CREATE TABLE IF NOT EXISTS public.kategori_lari (
    id SERIAL PRIMARY KEY,
    nama_kategori VARCHAR(100) NOT NULL,
    jarak_km INTEGER NOT NULL,
    harga INTEGER NOT NULL,
    kuota INTEGER DEFAULT 100
);

-- 3. Tabel reservasi
CREATE TABLE IF NOT EXISTS public.reservasi (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES public.users(id),
    kategori_id INTEGER NOT NULL REFERENCES public.kategori_lari(id),
    ukuran_jersey VARCHAR(5) NOT NULL,
    nomor_bib VARCHAR(20),
    status_bayar VARCHAR(20) DEFAULT 'Menunggu',
    tanggal_pesan TIMESTAMP WITHOUT TIME ZONE DEFAULT (NOW() AT TIME ZONE 'utc')
);

-- Index bantu untuk query relasi peserta & kategori
CREATE INDEX IF NOT EXISTS idx_reservasi_user_id ON public.reservasi(user_id);
CREATE INDEX IF NOT EXISTS idx_reservasi_kategori_id ON public.reservasi(kategori_id);

-- Aktifkan RLS agar tabel tidak terekspos lewat Supabase Data API publik (anon key).
-- Koneksi Flask via Connection String (role postgres) tetap memiliki akses penuh.
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.kategori_lari ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reservasi ENABLE ROW LEVEL SECURITY;

-- Data awal (seed) otomatis seperti di app.py:
-- Akun admin default (email: admin@run.id, password: admin123)
INSERT INTO public.users (nama, email, password_hash, role)
VALUES (
    'Panitia Admin',
    'admin@run.id',
    'scrypt:32768:8:1$wuTovp7FDx42HXOP$5652655e66c10203934ba040c2a681f55d1f802eec5441faf4f4fda661e7cd427e934ca5530330bb93a80d83a27db0e9b38ea472479ae768f4a6dbff4de2d90f',
    'admin'
)
ON CONFLICT (email) DO NOTHING;

-- Kategori lari awal (hanya diisi jika tabel masih kosong)
INSERT INTO public.kategori_lari (nama_kategori, jarak_km, harga, kuota)
SELECT v.nama_kategori, v.jarak_km, v.harga, v.kuota
FROM (
    VALUES
        ('5K Fun Run', 5, 150000, 200),
        ('10K Race', 10, 250000, 150),
        ('21K Half Marathon', 21, 400000, 100)
) AS v(nama_kategori, jarak_km, harga, kuota)
WHERE NOT EXISTS (SELECT 1 FROM public.kategori_lari);
