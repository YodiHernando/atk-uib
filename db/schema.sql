PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS petugas (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    nama TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    dibuat_pada TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sesi_login (
    id INTEGER PRIMARY KEY,
    petugas_id INTEGER NOT NULL REFERENCES petugas(id),
    token_hash TEXT NOT NULL UNIQUE,
    kedaluwarsa_pada TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ruangan (
    kode_cari TEXT PRIMARY KEY,
    kode_ruangan TEXT NOT NULL UNIQUE,
    nama TEXT NOT NULL,
    gedung TEXT NOT NULL,
    jenis TEXT NOT NULL,
    kapasitas INTEGER,
    jenis_ac TEXT,
    perangkat_tayang TEXT,
    aktif INTEGER NOT NULL DEFAULT 1 CHECK (aktif IN (0, 1))
);

CREATE TABLE IF NOT EXISTS item_inventaris (
    id INTEGER PRIMARY KEY,
    kode_cari TEXT NOT NULL REFERENCES ruangan(kode_cari),
    nama TEXT NOT NULL,
    jumlah INTEGER NOT NULL DEFAULT 1 CHECK (jumlah >= 0),
    aktif INTEGER NOT NULL DEFAULT 1 CHECK (aktif IN (0, 1)),
    UNIQUE (kode_cari, nama)
);

CREATE TABLE IF NOT EXISTS jadwal (
    id INTEGER PRIMARY KEY,
    kode_cari TEXT NOT NULL REFERENCES ruangan(kode_cari),
    jenis TEXT NOT NULL CHECK (jenis IN ('kuliah', 'kegiatan')),
    judul TEXT NOT NULL,
    pengampu TEXT NOT NULL,
    kelas_peserta TEXT,
    mulai TEXT NOT NULL,
    selesai TEXT NOT NULL,
    no_class INTEGER NOT NULL DEFAULT 0 CHECK (no_class IN (0, 1)),
    aktif INTEGER NOT NULL DEFAULT 1 CHECK (aktif IN (0, 1)),
    CHECK (selesai > mulai)
);

CREATE TABLE IF NOT EXISTS peminjaman (
    id INTEGER PRIMARY KEY,
    kode_cari TEXT NOT NULL REFERENCES ruangan(kode_cari),
    peminjam TEXT NOT NULL,
    catatan_ambil TEXT NOT NULL DEFAULT '',
    diambil_pada TEXT NOT NULL,
    petugas_ambil_id INTEGER NOT NULL REFERENCES petugas(id),
    diserahkan_dari_id INTEGER REFERENCES peminjaman(id),
    aktif INTEGER NOT NULL DEFAULT 1 CHECK (aktif IN (0, 1)),
    waktu_kembali TEXT,
    dicatat_tutup_pada TEXT,
    petugas_tutup_id INTEGER REFERENCES petugas(id),
    cara_tutup TEXT CHECK (cara_tutup IS NULL OR cara_tutup IN (
        'kembali', 'titip_security', 'serah_terima', 'koreksi', 'hilang'
    )),
    pengembali TEXT,
    kondisi TEXT,
    kelengkapan TEXT CHECK (kelengkapan IS NULL OR kelengkapan IN (
        'Lengkap', 'Tidak Lengkap'
    )),
    catatan_tutup TEXT,
    diterima_baak_pada TEXT,
    diterima_baak_oleh_id INTEGER REFERENCES petugas(id),
    input_susulan INTEGER NOT NULL DEFAULT 0 CHECK (input_susulan IN (0, 1)),
    dihapus_pada TEXT,
    dihapus_oleh INTEGER REFERENCES petugas(id),
    alasan_hapus TEXT,
    CHECK (
        (aktif = 1 AND waktu_kembali IS NULL AND cara_tutup IS NULL)
        OR (aktif = 0 AND waktu_kembali IS NOT NULL AND cara_tutup IS NOT NULL)
    )
);

CREATE UNIQUE INDEX IF NOT EXISTS satu_peminjaman_aktif_per_ruangan
    ON peminjaman(kode_cari) WHERE aktif = 1;

CREATE TABLE IF NOT EXISTS peminjaman_sesi (
    id INTEGER PRIMARY KEY,
    peminjaman_id INTEGER NOT NULL REFERENCES peminjaman(id),
    jadwal_id INTEGER REFERENCES jadwal(id),
    judul TEXT NOT NULL,
    pengampu TEXT NOT NULL,
    kelas_peserta TEXT,
    mulai TEXT NOT NULL,
    selesai TEXT NOT NULL,
    penanda TEXT NOT NULL CHECK (penanda IN (
        'pasti', 'ambil_lebih_awal', 'tambahan', 'tidak_terjadwal'
    )),
    status TEXT NOT NULL DEFAULT 'aktif' CHECK (status IN ('aktif', 'dibatalkan')),
    alasan_batal TEXT,
    dibatalkan_pada TEXT,
    dibatalkan_oleh_id INTEGER REFERENCES petugas(id),
    CHECK (selesai > mulai),
    CHECK (
        (status = 'aktif' AND dibatalkan_pada IS NULL AND dibatalkan_oleh_id IS NULL)
        OR (status = 'dibatalkan' AND dibatalkan_pada IS NOT NULL
            AND dibatalkan_oleh_id IS NOT NULL AND alasan_batal IS NOT NULL)
    )
);

CREATE TABLE IF NOT EXISTS item_checklist (
    peminjaman_id INTEGER NOT NULL REFERENCES peminjaman(id),
    item_id INTEGER NOT NULL REFERENCES item_inventaris(id),
    tahap TEXT NOT NULL CHECK (tahap IN ('ambil', 'tutup')),
    dicentang INTEGER NOT NULL CHECK (dicentang IN (0, 1)),
    PRIMARY KEY (peminjaman_id, item_id, tahap)
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY,
    waktu TEXT NOT NULL,
    petugas_id INTEGER NOT NULL REFERENCES petugas(id),
    aksi TEXT NOT NULL,
    peminjaman_id INTEGER REFERENCES peminjaman(id),
    detail TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_jadwal_ruangan_mulai
    ON jadwal(kode_cari, mulai);
CREATE INDEX IF NOT EXISTS idx_peminjaman_ruangan_diambil
    ON peminjaman(kode_cari, diambil_pada DESC);
CREATE INDEX IF NOT EXISTS idx_titipan_belum_diterima
    ON peminjaman(cara_tutup, diterima_baak_pada);
