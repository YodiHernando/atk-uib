"""Semua akses SQL aplikasi ATK UIB."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
import csv
from io import StringIO
import json
import sqlite3
from pathlib import Path
from typing import Sequence

from config import WIB
from core.errors import (
    AkunSudahAdaError,
    PeminjamanTidakDitemukanError,
    RuanganDititipSecurityError,
    RuanganSedangDipinjamError,
    RuanganTidakDitemukanError,
    StatusTidakSesuaiError,
    TidakAdaPeminjamanAktifError,
    ValidasiGagalError,
)
from core.kelengkapan import hitung_kelengkapan, perlu_catatan
from core.kode_ruangan import normalisasi_kode_ruangan
from core.sesi import batalkan_sesi as validasi_batalkan_sesi
from core.sesi import validasi_sesi_tidak_bentrok
from core.status import SesiPeminjaman
from core.waktu import pastikan_waktu_wib
from db.database import transaksi


@dataclass(frozen=True)
class SesiPeminjamanInput:
    """Sesi yang akan disalin ke riwayat peminjaman.

    Untuk sesi jadwal, isi `jadwal_id` dan `penanda`; kolom sesi disalin dari
    jadwal yang tersimpan. Untuk sesi manual, isi data waktu dan keterangan
    dengan `jadwal_id=None`.
    """

    jadwal_id: int | None
    penanda: str
    mulai: str | None = None
    selesai: str | None = None
    keterangan: str | None = None


def migrasi_schema_tahap_dua(connection: sqlite3.Connection) -> None:
    """Tambahkan kolom Tahap 2 dengan aman pada database MVP yang sudah ada."""
    migrasi = {
        "ruangan": {"aktif": "INTEGER NOT NULL DEFAULT 1 CHECK (aktif IN (0, 1))"},
        "item_inventaris": {"aktif": "INTEGER NOT NULL DEFAULT 1 CHECK (aktif IN (0, 1))"},
        "jadwal": {
            "no_class": "INTEGER NOT NULL DEFAULT 0 CHECK (no_class IN (0, 1))",
            "aktif": "INTEGER NOT NULL DEFAULT 1 CHECK (aktif IN (0, 1))",
        },
        "peminjaman": {
            "input_susulan": "INTEGER NOT NULL DEFAULT 0 CHECK (input_susulan IN (0, 1))",
            "dihapus_pada": "TEXT",
            "dihapus_oleh": "INTEGER REFERENCES petugas(id)",
            "alasan_hapus": "TEXT",
        },
    }
    for table, columns in migrasi.items():
        existing = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}
        for column, definition in columns.items():
            if column not in existing:
                connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def status_setup(connection: sqlite3.Connection) -> bool:
    """Kembalikan True jika akun petugas pertama belum dibuat."""
    return connection.execute("SELECT 1 FROM petugas LIMIT 1").fetchone() is None


def buat_petugas(
    connection: sqlite3.Connection,
    *,
    username: str,
    nama: str,
    password_hash: str,
    dibuat_pada: str,
) -> int:
    """Buat akun pertama secara atomik dan tolak setup berikutnya."""
    with transaksi(connection):
        if not status_setup(connection):
            raise AkunSudahAdaError("Akun petugas pertama sudah dibuat.")
        cursor = connection.execute(
            """INSERT INTO petugas (username, nama, password_hash, dibuat_pada)
               VALUES (?, ?, ?, ?)""",
            (username, nama, password_hash, dibuat_pada),
        )
        return cursor.lastrowid


def cari_petugas_username(
    connection: sqlite3.Connection, username: str
) -> dict[str, object] | None:
    row = connection.execute(
        "SELECT id, username, nama, password_hash FROM petugas WHERE username = ?",
        (username,),
    ).fetchone()
    return dict(row) if row else None


def buat_sesi_login(
    connection: sqlite3.Connection,
    *,
    petugas_id: int,
    token_hash: str,
    kedaluwarsa_pada: str,
) -> None:
    with transaksi(connection):
        connection.execute(
            """INSERT INTO sesi_login (petugas_id, token_hash, kedaluwarsa_pada)
               VALUES (?, ?, ?)""",
            (petugas_id, token_hash, kedaluwarsa_pada),
        )


def cari_petugas_dari_sesi(
    connection: sqlite3.Connection, *, token_hash: str, sekarang: str
) -> dict[str, object] | None:
    row = connection.execute(
        """SELECT p.id, p.username, p.nama, s.token_hash
           FROM sesi_login AS s JOIN petugas AS p ON p.id = s.petugas_id
           WHERE s.token_hash = ? AND s.kedaluwarsa_pada > ?""",
        (token_hash, sekarang),
    ).fetchone()
    return dict(row) if row else None


def hapus_sesi_login(connection: sqlite3.Connection, token_hash: str) -> None:
    with transaksi(connection):
        connection.execute("DELETE FROM sesi_login WHERE token_hash = ?", (token_hash,))


def cari_data_ruangan(
    connection: sqlite3.Connection, *, kode_cari: str, tanggal: date
) -> dict[str, object] | None:
    """Baca ruangan, inventaris, jadwal, pinjaman aktif, dan status titipan."""
    ruangan_row = connection.execute(
        "SELECT * FROM ruangan WHERE kode_cari = ? AND aktif = 1", (kode_cari,)
    ).fetchone()
    if ruangan_row is None:
        return None

    awal_hari = datetime.combine(tanggal, time.min, tzinfo=WIB).isoformat(timespec="seconds")
    akhir_hari = datetime.combine(
        date.fromordinal(tanggal.toordinal() + 1), time.min, tzinfo=WIB
    ).isoformat(timespec="seconds")
    inventaris = connection.execute(
        """SELECT id, nama, jumlah FROM item_inventaris
           WHERE kode_cari = ? AND aktif = 1 AND jumlah > 0 ORDER BY id""",
        (kode_cari,),
    ).fetchall()
    jadwal = connection.execute(
        """SELECT id, jenis, judul, pengampu, kelas_peserta, mulai, selesai
           FROM jadwal WHERE kode_cari = ? AND mulai >= ? AND mulai < ?
             AND aktif = 1 AND no_class = 0
           ORDER BY mulai, id""",
        (kode_cari, awal_hari, akhir_hari),
    ).fetchall()
    aktif_row = connection.execute(
        """SELECT p.id, p.peminjam, p.catatan_ambil, p.diambil_pada,
                  p.petugas_ambil_id, pet.nama AS petugas_ambil
           FROM peminjaman AS p JOIN petugas AS pet ON pet.id = p.petugas_ambil_id
           WHERE p.kode_cari = ? AND p.aktif = 1 AND p.dihapus_pada IS NULL""",
        (kode_cari,),
    ).fetchone()
    aktif: dict[str, object] | None = None
    if aktif_row:
        sesi_rows = connection.execute(
            """SELECT id, jadwal_id, judul, pengampu, kelas_peserta,
                      mulai, selesai, penanda, status
               FROM peminjaman_sesi WHERE peminjaman_id = ? AND status = 'aktif'
               ORDER BY mulai, id""",
            (aktif_row["id"],),
        ).fetchall()
        aktif = dict(aktif_row)
        aktif["sesi"] = [dict(row) for row in sesi_rows]

    titipan = connection.execute(
        """SELECT 1 FROM peminjaman
           WHERE kode_cari = ? AND cara_tutup = 'titip_security'
             AND diterima_baak_pada IS NULL AND dihapus_pada IS NULL LIMIT 1""",
        (kode_cari,),
    ).fetchone()
    return {
        "ruangan": dict(ruangan_row),
        "inventaris": [dict(row) for row in inventaris],
        "jadwal_hari_ini": [dict(row) for row in jadwal],
        "peminjaman_aktif": aktif,
        "ada_titipan_belum_diterima": titipan is not None,
    }


def detail_peminjaman(
    connection: sqlite3.Connection, *, peminjaman_id: int
) -> dict[str, object] | None:
    row = connection.execute(
        """SELECT p.*, r.kode_ruangan, r.nama AS nama_ruangan,
                  pa.nama AS petugas_ambil, pt.nama AS petugas_tutup,
                  ph.nama AS dihapus_oleh_nama
           FROM peminjaman AS p
           JOIN ruangan AS r ON r.kode_cari = p.kode_cari
           JOIN petugas AS pa ON pa.id = p.petugas_ambil_id
           LEFT JOIN petugas AS pt ON pt.id = p.petugas_tutup_id
           LEFT JOIN petugas AS ph ON ph.id = p.dihapus_oleh
           WHERE p.id = ?""",
        (peminjaman_id,),
    ).fetchone()
    if row is None:
        return None
    hasil = dict(row)
    hasil["sesi"] = [dict(item) for item in connection.execute(
        """SELECT id, jadwal_id, judul, pengampu, kelas_peserta, mulai, selesai,
                  penanda, status, alasan_batal, dibatalkan_pada
           FROM peminjaman_sesi WHERE peminjaman_id = ? ORDER BY mulai, id""",
        (peminjaman_id,),
    ).fetchall()]
    hasil["inventaris"] = [dict(item) for item in connection.execute(
        """SELECT i.id, i.nama, i.jumlah,
                  MAX(CASE WHEN c.tahap = 'ambil' THEN c.dicentang END) AS dibawa,
                  MAX(CASE WHEN c.tahap = 'tutup' THEN c.dicentang END) AS diterima
           FROM item_inventaris AS i
           JOIN peminjaman AS p ON p.kode_cari = i.kode_cari
           LEFT JOIN item_checklist AS c ON c.item_id = i.id AND c.peminjaman_id = p.id
           WHERE p.id = ? GROUP BY i.id ORDER BY i.id""",
        (peminjaman_id,),
    ).fetchall()]
    return hasil


def daftar_peminjaman_aktif(connection: sqlite3.Connection) -> list[dict[str, object]]:
    rows = connection.execute(
        """SELECT p.id, p.kode_cari, p.peminjam, p.catatan_ambil, p.diambil_pada,
                  p.petugas_ambil_id, p.aktif, r.kode_ruangan, r.nama AS nama_ruangan,
                  pet.nama AS petugas_ambil
           FROM peminjaman AS p
           JOIN ruangan AS r ON r.kode_cari = p.kode_cari
           JOIN petugas AS pet ON pet.id = p.petugas_ambil_id
           WHERE p.aktif = 1 AND p.dihapus_pada IS NULL
           ORDER BY p.diambil_pada DESC, p.id DESC"""
    ).fetchall()
    hasil = []
    for row in rows:
        item = dict(row)
        item["sesi"] = [dict(sesi) for sesi in connection.execute(
            """SELECT id, judul, pengampu, kelas_peserta, mulai, selesai, penanda, status
               FROM peminjaman_sesi WHERE peminjaman_id = ? AND status = 'aktif'
               ORDER BY mulai, id""",
            (row["id"],),
        ).fetchall()]
        hasil.append(item)
    return hasil


def daftar_titipan_belum_diterima(
    connection: sqlite3.Connection,
) -> list[dict[str, object]]:
    rows = connection.execute(
        """SELECT p.id AS peminjaman_id, p.peminjam, p.waktu_kembali,
                  p.dicatat_tutup_pada, p.kelengkapan, p.catatan_tutup,
                  r.kode_ruangan, r.nama AS nama_ruangan, pet.nama AS petugas_tutup
           FROM peminjaman AS p
           JOIN ruangan AS r ON r.kode_cari = p.kode_cari
           JOIN petugas AS pet ON pet.id = p.petugas_tutup_id
           WHERE p.aktif = 0 AND p.cara_tutup = 'titip_security'
             AND p.diterima_baak_pada IS NULL AND p.dihapus_pada IS NULL
           ORDER BY p.waktu_kembali ASC, p.id ASC"""
    ).fetchall()
    return [dict(row) for row in rows]


def terima_titipan_baak(
    connection: sqlite3.Connection, *, peminjaman_id: int, waktu: str, petugas_id: int
) -> None:
    with transaksi(connection):
        row = connection.execute(
            """SELECT id, kode_cari, peminjam, cara_tutup, diterima_baak_pada
               FROM peminjaman WHERE id = ?""",
            (peminjaman_id,),
        ).fetchone()
        if row is None:
            raise PeminjamanTidakDitemukanError("Titipan tidak ditemukan.")
        if row["cara_tutup"] != "titip_security" or row["diterima_baak_pada"] is not None:
            raise StatusTidakSesuaiError("Titipan ini sudah diterima atau bukan titipan security.")
        cursor = connection.execute(
            """UPDATE peminjaman SET diterima_baak_pada = ?, diterima_baak_oleh_id = ?
               WHERE id = ? AND cara_tutup = 'titip_security'
                 AND diterima_baak_pada IS NULL""",
            (waktu, petugas_id, peminjaman_id),
        )
        if cursor.rowcount != 1:
            raise StatusTidakSesuaiError("Titipan sudah diproses oleh petugas lain.")
        _catat_audit(
            connection, petugas_id=petugas_id, aksi="terima_titipan_baak",
            peminjaman_id=peminjaman_id, waktu=waktu,
            detail={"kode_cari": row["kode_cari"], "peminjam": row["peminjam"]},
        )


def riwayat_ruangan(
    connection: sqlite3.Connection, *, kode_cari: str
) -> list[dict[str, object]] | None:
    if connection.execute(
        "SELECT 1 FROM ruangan WHERE kode_cari = ?", (kode_cari,)
    ).fetchone() is None:
        return None
    rows = connection.execute(
        """SELECT p.id, p.kode_cari, r.kode_ruangan, r.nama AS nama_ruangan,
                  p.peminjam, p.catatan_ambil, p.diambil_pada, pa.nama AS petugas_ambil,
                  p.pengembali, p.waktu_kembali, p.dicatat_tutup_pada, p.cara_tutup,
                  p.kondisi, p.kelengkapan, p.catatan_tutup, p.diterima_baak_pada,
                  pt.nama AS petugas_tutup, pb.nama AS diterima_baak_oleh,
                  p.aktif, p.diserahkan_dari_id, p.input_susulan, p.dihapus_pada,
                  p.dihapus_oleh, p.alasan_hapus, ph.nama AS dihapus_oleh_nama
           FROM peminjaman AS p
           JOIN ruangan AS r ON r.kode_cari = p.kode_cari
           JOIN petugas AS pa ON pa.id = p.petugas_ambil_id
           LEFT JOIN petugas AS pt ON pt.id = p.petugas_tutup_id
           LEFT JOIN petugas AS pb ON pb.id = p.diterima_baak_oleh_id
           LEFT JOIN petugas AS ph ON ph.id = p.dihapus_oleh
           WHERE p.kode_cari = ? ORDER BY p.diambil_pada DESC, p.id DESC""",
        (kode_cari,),
    ).fetchall()
    hasil = []
    for row in rows:
        item = dict(row)
        item["sesi"] = [dict(sesi) for sesi in connection.execute(
            """SELECT id, jadwal_id, judul, pengampu, kelas_peserta, mulai, selesai,
                      penanda, status, alasan_batal FROM peminjaman_sesi
               WHERE peminjaman_id = ? ORDER BY mulai, id""",
            (row["id"],),
        ).fetchall()]
        hasil.append(item)
    return hasil


def jadwal_tanggal(
    connection: sqlite3.Connection, *, tanggal: date
) -> list[dict[str, object]]:
    awal = datetime.combine(tanggal, time.min, tzinfo=WIB).isoformat(timespec="seconds")
    akhir = (datetime.combine(tanggal, time.min, tzinfo=WIB) + timedelta(days=1)).isoformat(timespec="seconds")
    rows = connection.execute(
        """SELECT j.id, j.kode_cari, r.kode_ruangan, r.nama AS nama_ruangan,
                  r.gedung, j.jenis, j.judul, j.pengampu, j.kelas_peserta,
                  j.mulai, j.selesai, j.no_class
           FROM jadwal AS j JOIN ruangan AS r ON r.kode_cari = j.kode_cari
           WHERE j.mulai >= ? AND j.mulai < ? AND j.aktif = 1 AND r.aktif = 1
           ORDER BY r.kode_ruangan, j.mulai, j.id""",
        (awal, akhir),
    ).fetchall()
    return [dict(row) for row in rows]


def laporan_peminjaman(
    connection: sqlite3.Connection, *, mulai: date, sampai: date
) -> list[dict[str, object]]:
    awal = datetime.combine(mulai, time.min, tzinfo=WIB).isoformat(timespec="seconds")
    akhir = (datetime.combine(sampai, time.min, tzinfo=WIB) + timedelta(days=1)).isoformat(timespec="seconds")
    rows = connection.execute(
        """SELECT p.id, p.diambil_pada, r.kode_ruangan, p.peminjam,
                  pa.nama AS petugas_ambil, p.pengembali, p.waktu_kembali,
                  p.cara_tutup, p.kelengkapan, pt.nama AS petugas_tutup,
                  p.diterima_baak_pada, p.catatan_tutup, p.aktif,
                  p.input_susulan, p.dihapus_pada, p.alasan_hapus, ph.nama AS dihapus_oleh_nama
           FROM peminjaman AS p JOIN ruangan AS r ON r.kode_cari = p.kode_cari
           JOIN petugas AS pa ON pa.id = p.petugas_ambil_id
           LEFT JOIN petugas AS pt ON pt.id = p.petugas_tutup_id
           LEFT JOIN petugas AS ph ON ph.id = p.dihapus_oleh
           WHERE p.diambil_pada >= ? AND p.diambil_pada < ?
           ORDER BY p.diambil_pada, p.id""",
        (awal, akhir),
    ).fetchall()
    hasil = []
    for row in rows:
        item = dict(row)
        item["sesi"] = [dict(sesi) for sesi in connection.execute(
            """SELECT id, judul, pengampu, kelas_peserta, mulai, selesai, penanda, status
               FROM peminjaman_sesi WHERE peminjaman_id = ? ORDER BY mulai, id""",
            (row["id"],),
        ).fetchall()]
        hasil.append(item)
    return hasil


def daftar_ruangan_pengelolaan(connection: sqlite3.Connection) -> list[dict[str, object]]:
    rows = connection.execute(
        """SELECT r.*, COUNT(i.id) AS jumlah_inventaris
           FROM ruangan AS r LEFT JOIN item_inventaris AS i
             ON i.kode_cari = r.kode_cari AND i.aktif = 1
           GROUP BY r.kode_cari ORDER BY r.aktif DESC, r.kode_ruangan"""
    ).fetchall()
    return [dict(row) for row in rows]


def daftar_inventaris_ruangan(
    connection: sqlite3.Connection, *, kode_cari: str
) -> list[dict[str, object]] | None:
    if connection.execute("SELECT 1 FROM ruangan WHERE kode_cari = ?", (kode_cari,)).fetchone() is None:
        return None
    rows = connection.execute(
        """SELECT id, kode_cari, nama, jumlah, aktif FROM item_inventaris
           WHERE kode_cari = ? ORDER BY aktif DESC, nama, id""", (kode_cari,)
    ).fetchall()
    return [dict(row) for row in rows]


def simpan_ruangan(
    connection: sqlite3.Connection, *, kode_cari: str, kode_ruangan: str, nama: str,
    gedung: str, jenis: str, kapasitas: int | None, jenis_ac: str | None,
    perangkat_tayang: str | None, petugas_id: int, waktu: str,
    kode_lama: str | None = None,
) -> None:
    if not all(value.strip() for value in (kode_ruangan, nama, gedung, jenis)):
        raise ValidasiGagalError("Kode, nama, gedung, dan jenis ruangan wajib diisi.")
    with transaksi(connection):
        if kode_lama is None:
            connection.execute(
                """INSERT INTO ruangan
                   (kode_cari, kode_ruangan, nama, gedung, jenis, kapasitas, jenis_ac,
                    perangkat_tayang, aktif) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                (kode_cari, kode_ruangan, nama, gedung, jenis, kapasitas, jenis_ac, perangkat_tayang),
            )
            aksi = "tambah_ruangan"
        else:
            row = connection.execute("SELECT kode_cari FROM ruangan WHERE kode_cari = ?", (kode_lama,)).fetchone()
            if row is None:
                raise RuanganTidakDitemukanError("Ruangan tidak ditemukan.")
            if kode_lama != kode_cari:
                connection.execute(
                    """INSERT INTO ruangan
                       (kode_cari, kode_ruangan, nama, gedung, jenis, kapasitas, jenis_ac,
                        perangkat_tayang, aktif) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                    (kode_cari, kode_ruangan, nama, gedung, jenis, kapasitas, jenis_ac, perangkat_tayang),
                )
                for table in ("item_inventaris", "jadwal", "peminjaman"):
                    connection.execute(f"UPDATE {table} SET kode_cari = ? WHERE kode_cari = ?",
                                       (kode_cari, kode_lama))
                connection.execute("DELETE FROM ruangan WHERE kode_cari = ?", (kode_lama,))
                aksi = "ubah_ruangan"
                _catat_audit(connection, petugas_id=petugas_id, aksi=aksi, peminjaman_id=None,
                             waktu=waktu, detail={"kode_ruangan_lama": kode_lama,
                                                 "kode_ruangan": kode_ruangan})
                return
            connection.execute(
                """UPDATE ruangan SET kode_cari = ?, kode_ruangan = ?, nama = ?, gedung = ?,
                   jenis = ?, kapasitas = ?, jenis_ac = ?, perangkat_tayang = ?, aktif = 1
                   WHERE kode_cari = ?""",
                (kode_cari, kode_ruangan, nama, gedung, jenis, kapasitas, jenis_ac,
                 perangkat_tayang, kode_lama),
            )
            aksi = "ubah_ruangan"
        _catat_audit(connection, petugas_id=petugas_id, aksi=aksi, peminjaman_id=None,
                     waktu=waktu, detail={"kode_ruangan": kode_ruangan})


def arsipkan_ruangan(
    connection: sqlite3.Connection, *, kode_cari: str, petugas_id: int, waktu: str
) -> None:
    with transaksi(connection):
        room = connection.execute(
            "SELECT kode_ruangan, aktif FROM ruangan WHERE kode_cari = ?", (kode_cari,)
        ).fetchone()
        if room is None or not room["aktif"]:
            raise RuanganTidakDitemukanError("Ruangan aktif tidak ditemukan.")
        dipakai = connection.execute(
            """SELECT 1 FROM peminjaman WHERE kode_cari = ? AND
               (aktif = 1 OR (cara_tutup = 'titip_security' AND diterima_baak_pada IS NULL
                              AND dihapus_pada IS NULL)) LIMIT 1""", (kode_cari,)
        ).fetchone()
        if dipakai:
            raise StatusTidakSesuaiError("Ruangan dengan peminjaman aktif atau titipan tertunda tidak dapat diarsipkan.")
        connection.execute("UPDATE ruangan SET aktif = 0 WHERE kode_cari = ?", (kode_cari,))
        _catat_audit(connection, petugas_id=petugas_id, aksi="arsip_ruangan", peminjaman_id=None,
                     waktu=waktu, detail={"kode_ruangan": room["kode_ruangan"]})


def simpan_item_inventaris(
    connection: sqlite3.Connection, *, kode_cari: str, nama: str, jumlah: int,
    petugas_id: int, waktu: str, item_id: int | None = None,
) -> int:
    if not nama.strip():
        raise ValidasiGagalError("Nama item inventaris wajib diisi.")
    with transaksi(connection):
        room = connection.execute("SELECT 1 FROM ruangan WHERE kode_cari = ? AND aktif = 1", (kode_cari,)).fetchone()
        if room is None:
            raise RuanganTidakDitemukanError("Ruangan aktif tidak ditemukan.")
        if connection.execute(
            """SELECT 1 FROM peminjaman WHERE kode_cari = ? AND
               (aktif = 1 OR (cara_tutup = 'titip_security' AND diterima_baak_pada IS NULL
                              AND dihapus_pada IS NULL)) LIMIT 1""", (kode_cari,)
        ).fetchone():
            raise StatusTidakSesuaiError("Inventaris tidak dapat diubah selama paket dipinjam atau masih dititipkan.")
        if item_id is None:
            connection.execute(
                """INSERT INTO item_inventaris (kode_cari, nama, jumlah, aktif)
                   VALUES (?, ?, ?, 1) ON CONFLICT(kode_cari, nama)
                   DO UPDATE SET jumlah=excluded.jumlah, aktif=1""",
                (kode_cari, nama, jumlah),
            )
            hasil_id = int(connection.execute(
                "SELECT id FROM item_inventaris WHERE kode_cari = ? AND nama = ?",
                (kode_cari, nama),
            ).fetchone()[0])
            aksi = "tambah_inventaris"
        else:
            row = connection.execute(
                "SELECT kode_cari FROM item_inventaris WHERE id = ?", (item_id,)
            ).fetchone()
            if row is None or row["kode_cari"] != kode_cari:
                raise ValidasiGagalError("Item inventaris tidak ditemukan pada ruangan ini.")
            previous = connection.execute(
                "SELECT nama FROM item_inventaris WHERE id = ?", (item_id,)
            ).fetchone()
            has_history = connection.execute(
                "SELECT 1 FROM item_checklist WHERE item_id = ? LIMIT 1", (item_id,)
            ).fetchone()
            if previous["nama"] != nama and has_history:
                connection.execute("UPDATE item_inventaris SET aktif = 0 WHERE id = ?", (item_id,))
                connection.execute(
                    """INSERT INTO item_inventaris (kode_cari, nama, jumlah, aktif)
                       VALUES (?, ?, ?, 1) ON CONFLICT(kode_cari, nama)
                       DO UPDATE SET jumlah=excluded.jumlah, aktif=1""",
                    (kode_cari, nama, jumlah),
                )
                hasil_id = int(connection.execute(
                    "SELECT id FROM item_inventaris WHERE kode_cari = ? AND nama = ?",
                    (kode_cari, nama),
                ).fetchone()[0])
            else:
                connection.execute(
                    "UPDATE item_inventaris SET nama = ?, jumlah = ?, aktif = 1 WHERE id = ?",
                    (nama, jumlah, item_id),
                )
                hasil_id = item_id
            aksi = "ubah_inventaris"
        _catat_audit(connection, petugas_id=petugas_id, aksi=aksi, peminjaman_id=None,
                     waktu=waktu, detail={"kode_cari": kode_cari, "item_id": hasil_id, "nama": nama})
        return hasil_id


def arsipkan_item_inventaris(
    connection: sqlite3.Connection, *, kode_cari: str, item_id: int,
    petugas_id: int, waktu: str,
) -> None:
    with transaksi(connection):
        if connection.execute(
            """SELECT 1 FROM peminjaman WHERE kode_cari = ? AND
               (aktif = 1 OR (cara_tutup = 'titip_security' AND diterima_baak_pada IS NULL
                              AND dihapus_pada IS NULL)) LIMIT 1""", (kode_cari,)
        ).fetchone():
            raise StatusTidakSesuaiError("Inventaris tidak dapat diarsipkan selama paket dipinjam atau masih dititipkan.")
        cursor = connection.execute(
            "UPDATE item_inventaris SET aktif = 0 WHERE id = ? AND kode_cari = ? AND aktif = 1",
            (item_id, kode_cari),
        )
        if cursor.rowcount != 1:
            raise ValidasiGagalError("Item inventaris aktif tidak ditemukan pada ruangan ini.")
        _catat_audit(connection, petugas_id=petugas_id, aksi="arsip_inventaris",
                     peminjaman_id=None, waktu=waktu,
                     detail={"kode_cari": kode_cari, "item_id": item_id})


def ubah_peminjaman(
    connection: sqlite3.Connection, *, peminjaman_id: int, peminjam: str | None,
    catatan_ambil: str | None, alasan: str, petugas_id: int, waktu: str,
) -> None:
    if not alasan.strip():
        raise ValidasiGagalError("Alasan perubahan wajib diisi.")
    with transaksi(connection):
        row = connection.execute(
            "SELECT peminjam, catatan_ambil, dihapus_pada FROM peminjaman WHERE id = ?",
            (peminjaman_id,),
        ).fetchone()
        if row is None:
            raise PeminjamanTidakDitemukanError("Peminjaman tidak ditemukan.")
        if row["dihapus_pada"] is not None:
            raise StatusTidakSesuaiError("Peminjaman yang sudah dihapus lunak tidak dapat diubah.")
        perubahan = {}
        next_peminjam = row["peminjam"]
        next_catatan = row["catatan_ambil"]
        if peminjam is not None:
            next_peminjam = peminjam.strip()
            if not next_peminjam:
                raise ValidasiGagalError("Peminjam tidak boleh kosong.")
            perubahan["peminjam"] = {"lama": row["peminjam"], "baru": next_peminjam}
        if catatan_ambil is not None:
            next_catatan = catatan_ambil.strip()
            perubahan["catatan_ambil"] = {"lama": row["catatan_ambil"], "baru": next_catatan}
        if not perubahan:
            raise ValidasiGagalError("Isi data peminjaman yang akan diubah.")
        connection.execute(
            "UPDATE peminjaman SET peminjam = ?, catatan_ambil = ? WHERE id = ?",
            (next_peminjam, next_catatan, peminjaman_id),
        )
        _catat_audit(connection, petugas_id=petugas_id, aksi="ubah_peminjaman",
                     peminjaman_id=peminjaman_id, waktu=waktu,
                     detail={"perubahan": perubahan, "alasan": alasan.strip()})


def hapus_permanen_peminjaman(
    connection: sqlite3.Connection, *, peminjaman_id: int, alasan: str,
    waktu: str, petugas_id: int,
) -> None:
    if not alasan.strip():
        raise ValidasiGagalError("Alasan penghapusan wajib diisi.")
    with transaksi(connection):
        row = connection.execute(
            """SELECT aktif, cara_tutup, diterima_baak_pada
               FROM peminjaman WHERE id = ?""", (peminjaman_id,)
        ).fetchone()
        if row is None:
            raise PeminjamanTidakDitemukanError("Peminjaman tidak ditemukan.")
        if row["aktif"]:
            raise StatusTidakSesuaiError("Peminjaman aktif tidak dapat dihapus permanen.")
        if row["cara_tutup"] == "titip_security" and row["diterima_baak_pada"] is None:
            raise StatusTidakSesuaiError("Titipan security yang belum diterima tidak dapat dihapus.")

        # Keep audit event metadata, but redact the transaction details being removed.
        connection.execute(
            "UPDATE audit_log SET peminjaman_id = NULL, detail = ? WHERE peminjaman_id = ?",
            (json.dumps({"data_transaksi_dihapus": peminjaman_id}, sort_keys=True), peminjaman_id),
        )
        connection.execute(
            "UPDATE peminjaman SET diserahkan_dari_id = NULL WHERE diserahkan_dari_id = ?",
            (peminjaman_id,),
        )
        connection.execute("DELETE FROM item_checklist WHERE peminjaman_id = ?", (peminjaman_id,))
        connection.execute("DELETE FROM peminjaman_sesi WHERE peminjaman_id = ?", (peminjaman_id,))
        connection.execute("DELETE FROM peminjaman WHERE id = ?", (peminjaman_id,))
        _catat_audit(
            connection, petugas_id=petugas_id, aksi="hapus_permanen_peminjaman",
            peminjaman_id=None, waktu=waktu,
            detail={"peminjaman_id_dihapus": peminjaman_id, "alasan": alasan.strip()},
        )


def tandai_jadwal_no_class(
    connection: sqlite3.Connection, *, jadwal_id: int, tanggal: date,
    petugas_id: int, waktu: str,
) -> None:
    with transaksi(connection):
        row = connection.execute(
            """SELECT j.kode_cari, j.judul, j.mulai, j.no_class, j.aktif
               FROM jadwal AS j JOIN ruangan AS r ON r.kode_cari = j.kode_cari
               WHERE j.id = ? AND r.aktif = 1""",
            (jadwal_id,),
        ).fetchone()
        if row is None or not row["aktif"] or str(row["mulai"])[:10] != tanggal.isoformat():
            raise StatusTidakSesuaiError("No Class hanya dapat ditandai pada jadwal hari ini yang aktif.")
        if row["no_class"]:
            raise StatusTidakSesuaiError("Jadwal ini sudah ditandai No Class.")
        tercakup = connection.execute(
            """SELECT 1 FROM peminjaman_sesi AS ps JOIN peminjaman AS p
               ON p.id = ps.peminjaman_id WHERE ps.jadwal_id = ?
                 AND p.dihapus_pada IS NULL LIMIT 1""", (jadwal_id,)
        ).fetchone()
        if tercakup:
            raise StatusTidakSesuaiError("Jadwal tidak dapat ditandai No Class setelah sesi dicakup peminjaman.")
        connection.execute("UPDATE jadwal SET no_class = 1 WHERE id = ?", (jadwal_id,))
        _catat_audit(connection, petugas_id=petugas_id, aksi="tandai_no_class",
                     peminjaman_id=None, waktu=waktu,
                     detail={"jadwal_id": jadwal_id, "judul": row["judul"], "kode_cari": row["kode_cari"]})


def jadwal_untuk_tanggal_ruangan(
    connection: sqlite3.Connection, *, kode_cari: str, tanggal: date
) -> list[dict[str, object]]:
    awal = datetime.combine(tanggal, time.min, tzinfo=WIB).isoformat(timespec="seconds")
    akhir = (datetime.combine(tanggal, time.min, tzinfo=WIB) + timedelta(days=1)).isoformat(timespec="seconds")
    rows = connection.execute(
        """SELECT id, jenis, judul, pengampu, kelas_peserta, mulai, selesai
           FROM jadwal WHERE kode_cari = ? AND mulai >= ? AND mulai < ?
             AND aktif = 1 AND no_class = 0 ORDER BY mulai, id""",
        (kode_cari, awal, akhir),
    ).fetchall()
    return [dict(row) for row in rows]


def impor_csv_pengelolaan(
    connection: sqlite3.Connection, *, jenis: str, isi: str,
    petugas_id: int, waktu: str,
) -> int:
    """Validasi dan terapkan satu CSV sebagai satu transaksi."""
    kontrak = {
        "ruangan": {"kode_ruangan", "nama", "gedung", "jenis", "kapasitas", "jenis_ac", "perangkat_tayang"},
        "inventaris": {"kode_ruangan", "nama", "jumlah"},
        "jadwal_kuliah": {"kode_ruangan", "judul", "pengampu", "kelas_peserta", "mulai", "selesai"},
        "kegiatan": {"kode_ruangan", "judul", "pengampu", "mulai", "selesai"},
    }
    if jenis not in kontrak:
        raise ValidasiGagalError("Jenis CSV tidak dikenal.")
    try:
        reader = csv.DictReader(StringIO(isi.lstrip("\ufeff")))
        if reader.fieldnames is None or not kontrak[jenis].issubset(set(reader.fieldnames)):
            raise ValidasiGagalError("Kolom header CSV tidak sesuai format.")
        rows = list(reader)
        if not rows:
            raise ValidasiGagalError("CSV tidak memiliki baris data.")
        for row in rows:
            if any(not (row.get(key) or "").strip() for key in kontrak[jenis]
                   if key not in {"kapasitas", "jenis_ac", "perangkat_tayang", "kelas_peserta"}):
                raise ValidasiGagalError("CSV memiliki nilai wajib yang kosong.")
    except csv.Error as exc:
        raise ValidasiGagalError("Format CSV tidak valid.") from exc

    with transaksi(connection):
        if jenis == "ruangan":
            for row in rows:
                kode = row["kode_ruangan"].strip()
                kode_cari = normalisasi_kode_ruangan(kode)
                if not kode_cari:
                    raise ValidasiGagalError("Kode ruangan di CSV wajib valid.")
                capacity = int((row.get("kapasitas") or "").strip()) if (row.get("kapasitas") or "").strip() else None
                if capacity is not None and capacity < 1:
                    raise ValidasiGagalError("Kapasitas ruangan harus lebih dari nol.")
                connection.execute(
                    """INSERT INTO ruangan (kode_cari, kode_ruangan, nama, gedung, jenis,
                       kapasitas, jenis_ac, perangkat_tayang, aktif)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
                       ON CONFLICT(kode_cari) DO UPDATE SET kode_ruangan=excluded.kode_ruangan,
                       nama=excluded.nama, gedung=excluded.gedung, jenis=excluded.jenis,
                       kapasitas=excluded.kapasitas, jenis_ac=excluded.jenis_ac,
                       perangkat_tayang=excluded.perangkat_tayang, aktif=1""",
                    (kode_cari, kode, row["nama"].strip(), row["gedung"].strip(),
                     row["jenis"].strip(), capacity, (row.get("jenis_ac") or "").strip() or None,
                     (row.get("perangkat_tayang") or "").strip() or None),
                )
        elif jenis == "inventaris":
            for row in rows:
                kode_cari = normalisasi_kode_ruangan(row["kode_ruangan"].strip())
                jumlah = int(row["jumlah"])
                if jumlah < 0 or connection.execute(
                    "SELECT 1 FROM ruangan WHERE kode_cari = ? AND aktif = 1", (kode_cari,)
                ).fetchone() is None:
                    raise ValidasiGagalError("Jumlah inventaris atau kode ruangan tidak valid.")
                if connection.execute(
                    """SELECT 1 FROM peminjaman WHERE kode_cari = ? AND
                       (aktif = 1 OR (cara_tutup = 'titip_security' AND diterima_baak_pada IS NULL
                                      AND dihapus_pada IS NULL)) LIMIT 1""", (kode_cari,)
                ).fetchone():
                    raise StatusTidakSesuaiError("CSV inventaris tidak dapat diterapkan saat paket dipinjam atau masih dititipkan.")
                connection.execute(
                    """INSERT INTO item_inventaris (kode_cari, nama, jumlah, aktif)
                       VALUES (?, ?, ?, 1) ON CONFLICT(kode_cari, nama)
                       DO UPDATE SET jumlah=excluded.jumlah, aktif=1""",
                    (kode_cari, row["nama"].strip(), jumlah),
                )
        else:
            source = "kuliah" if jenis == "jadwal_kuliah" else "kegiatan"
            connection.execute("UPDATE jadwal SET aktif = 0 WHERE jenis = ?", (source,))
            identity_seen = set()
            for row in rows:
                kode_cari = normalisasi_kode_ruangan(row["kode_ruangan"].strip())
                if connection.execute(
                    "SELECT 1 FROM ruangan WHERE kode_cari = ? AND aktif = 1", (kode_cari,)
                ).fetchone() is None:
                    raise ValidasiGagalError("CSV jadwal berisi kode ruangan yang tidak aktif atau tidak terdaftar.")
                mulai_dt, selesai_dt = datetime.fromisoformat(row["mulai"]), datetime.fromisoformat(row["selesai"])
                pastikan_waktu_wib(mulai_dt)
                pastikan_waktu_wib(selesai_dt)
                if selesai_dt <= mulai_dt:
                    raise ValidasiGagalError("Waktu selesai sesi harus setelah waktu mulai.")
                identity = (kode_cari, source, mulai_dt.isoformat(timespec="seconds"))
                if identity in identity_seen:
                    raise ValidasiGagalError("CSV memiliki sesi duplikat pada ruangan dan waktu mulai yang sama.")
                identity_seen.add(identity)
                previous = connection.execute(
                    "SELECT id FROM jadwal WHERE kode_cari = ? AND jenis = ? AND mulai = ? LIMIT 1",
                    (kode_cari, source, mulai_dt.isoformat(timespec="seconds")),
                ).fetchone()
                kelas = (row.get("kelas_peserta") or "").strip() or None
                if previous:
                    connection.execute(
                        """UPDATE jadwal SET judul=?, pengampu=?, kelas_peserta=?, selesai=?, aktif=1
                           WHERE id=?""",
                        (row["judul"].strip(), row["pengampu"].strip(), kelas,
                         selesai_dt.isoformat(timespec="seconds"), previous["id"]),
                    )
                else:
                    connection.execute(
                        """INSERT INTO jadwal
                           (kode_cari, jenis, judul, pengampu, kelas_peserta, mulai, selesai, aktif)
                           VALUES (?, ?, ?, ?, ?, ?, ?, 1)""",
                        (kode_cari, source, row["judul"].strip(), row["pengampu"].strip(), kelas,
                         mulai_dt.isoformat(timespec="seconds"), selesai_dt.isoformat(timespec="seconds")),
                    )
        _catat_audit(connection, petugas_id=petugas_id, aksi="impor_csv_" + jenis,
                     peminjaman_id=None, waktu=waktu, detail={"jumlah_baris": len(rows)})
    return len(rows)


def tutup_peminjaman(
    connection: sqlite3.Connection, *, peminjaman_id: int, item_diterima_ids: Sequence[int],
    pengembali: str, kondisi: str, cara: str, catatan: str,
    waktu_kembali: str, dicatat_pada: str, petugas_id: int,
) -> str | None:
    with transaksi(connection):
        pinjam = _peminjaman_aktif(connection, peminjaman_id)
        semua = _item_ids(connection, pinjam["kode_cari"])
        diterima = set(item_diterima_ids)
        _validasi_item_dan_catatan(
            semua, diterima, catatan=catatan,
            pengembali=pengembali, periksa_pengembali=True,
        )
        kelengkapan = hitung_kelengkapan(semua, diterima)
        connection.execute(
            """UPDATE peminjaman SET aktif = 0, waktu_kembali = ?, dicatat_tutup_pada = ?,
               petugas_tutup_id = ?, cara_tutup = ?, pengembali = ?, kondisi = ?,
               kelengkapan = ?, catatan_tutup = ? WHERE id = ? AND aktif = 1""",
            (waktu_kembali, dicatat_pada, petugas_id, cara, pengembali.strip(),
             kondisi.strip(), kelengkapan, catatan.strip(), peminjaman_id),
        )
        _simpan_checklist(connection, peminjaman_id=peminjaman_id, semua_item=semua,
                          item_terpilih=diterima, tahap="tutup")
        _catat_audit(connection, petugas_id=petugas_id, aksi="kembali", peminjaman_id=peminjaman_id,
                     waktu=dicatat_pada, detail={"cara": cara, "kelengkapan": kelengkapan,
                                                 "pengembali": pengembali.strip()})
    return kelengkapan


def koreksi_peminjaman(
    connection: sqlite3.Connection, *, peminjaman_id: int, item_diterima_ids: Sequence[int],
    pengembali: str, kondisi: str, alasan: str, waktu_kembali: str,
    dicatat_pada: str, petugas_id: int,
) -> str | None:
    with transaksi(connection):
        if not alasan.strip():
            raise ValidasiGagalError("Alasan koreksi wajib diisi.")
        pinjam = _peminjaman_aktif(connection, peminjaman_id)
        semua = _item_ids(connection, pinjam["kode_cari"])
        diterima = set(item_diterima_ids)
        _validasi_item_dan_catatan(semua, diterima, catatan=alasan,
                                   pengembali=pengembali, periksa_pengembali=True)
        kelengkapan = hitung_kelengkapan(semua, diterima)
        connection.execute(
            """UPDATE peminjaman SET aktif = 0, waktu_kembali = ?, dicatat_tutup_pada = ?,
               petugas_tutup_id = ?, cara_tutup = 'koreksi', pengembali = ?, kondisi = ?,
               kelengkapan = ?, catatan_tutup = ? WHERE id = ? AND aktif = 1""",
            (waktu_kembali, dicatat_pada, petugas_id, pengembali.strip(), kondisi.strip(),
             kelengkapan, alasan.strip(), peminjaman_id),
        )
        _simpan_checklist(connection, peminjaman_id=peminjaman_id, semua_item=semua,
                          item_terpilih=diterima, tahap="tutup")
        _catat_audit(connection, petugas_id=petugas_id, aksi="koreksi", peminjaman_id=peminjaman_id,
                     waktu=dicatat_pada, detail={"waktu_kembali": waktu_kembali,
                                                 "kelengkapan": kelengkapan,
                                                 "alasan": alasan.strip()})
    return kelengkapan


def tutup_hilang(
    connection: sqlite3.Connection, *, peminjaman_id: int, item_diterima_ids: Sequence[int],
    alasan: str, waktu: str, petugas_id: int,
) -> None:
    with transaksi(connection):
        pinjam = _peminjaman_aktif(connection, peminjaman_id)
        semua = _item_ids(connection, pinjam["kode_cari"])
        diterima = set(item_diterima_ids)
        if not diterima.issubset(semua):
            raise ValidasiGagalError("Checklist berisi item yang bukan milik ruangan ini.")
        if len(alasan.strip()) < 10:
            raise ValidasiGagalError("Alasan kehilangan minimal 10 karakter.")
        connection.execute(
            """UPDATE peminjaman SET aktif = 0, waktu_kembali = ?, dicatat_tutup_pada = ?,
               petugas_tutup_id = ?, cara_tutup = 'hilang', kelengkapan = 'Tidak Lengkap',
               pengembali = '', kondisi = '', catatan_tutup = ? WHERE id = ? AND aktif = 1""",
            (waktu, waktu, petugas_id, alasan.strip(), peminjaman_id),
        )
        _simpan_checklist(connection, peminjaman_id=peminjaman_id, semua_item=semua,
                          item_terpilih=diterima, tahap="tutup")
        _catat_audit(connection, petugas_id=petugas_id, aksi="hilang", peminjaman_id=peminjaman_id,
                     waktu=waktu, detail={"item_ditemukan": sorted(diterima),
                                          "alasan": alasan.strip()})


def tambah_sesi(
    connection: sqlite3.Connection, *, peminjaman_id: int,
    sesi: SesiPeminjamanInput, waktu: str, petugas_id: int,
) -> tuple[int, str]:
    with transaksi(connection):
        pinjam = _peminjaman_aktif(connection, peminjaman_id)
        rows = connection.execute(
            "SELECT id, mulai, selesai, status, alasan_batal FROM peminjaman_sesi WHERE peminjaman_id = ?",
            (peminjaman_id,),
        ).fetchall()
        aktif = [SesiPeminjaman(int(row["id"]), _waktu_dari_db(row["mulai"]),
                                _waktu_dari_db(row["selesai"]), str(row["status"]), row["alasan_batal"])
                 for row in rows]
        if sesi.jadwal_id is not None:
            jadwal = connection.execute(
                """SELECT mulai, selesai FROM jadwal WHERE id = ? AND kode_cari = ?
                   AND aktif = 1 AND no_class = 0""",
                (sesi.jadwal_id, pinjam["kode_cari"]),
            ).fetchone()
            if jadwal is None:
                raise ValidasiGagalError("Sesi jadwal tidak ditemukan untuk ruangan ini.")
            if any(row["jadwal_id"] == sesi.jadwal_id for row in connection.execute(
                "SELECT jadwal_id FROM peminjaman_sesi WHERE peminjaman_id = ? AND jadwal_id = ?",
                (peminjaman_id, sesi.jadwal_id),
            )):
                raise ValidasiGagalError("Sesi jadwal ini sudah dicakup peminjaman.")
            mulai, selesai = _waktu_dari_db(jadwal["mulai"]), _waktu_dari_db(jadwal["selesai"])
            judul = str(connection.execute("SELECT judul FROM jadwal WHERE id = ?", (sesi.jadwal_id,)).fetchone()[0])
        else:
            if not sesi.mulai or not sesi.selesai or not sesi.keterangan or not sesi.keterangan.strip():
                raise ValidasiGagalError("Sesi manual memerlukan waktu dan keterangan.")
            mulai, selesai, judul = _waktu_dari_db(sesi.mulai), _waktu_dari_db(sesi.selesai), sesi.keterangan.strip()
        validasi_sesi_tidak_bentrok(mulai=mulai, selesai=selesai, sesi_aktif=aktif)
        _simpan_sesi(connection, peminjaman_id=peminjaman_id, sesi=sesi, kode_cari=pinjam["kode_cari"])
        sesi_id = int(connection.execute("SELECT last_insert_rowid()").fetchone()[0])
        _catat_audit(connection, petugas_id=petugas_id, aksi="tambah_sesi", peminjaman_id=peminjaman_id,
                     waktu=waktu, detail={"judul": judul, "mulai": mulai.isoformat(timespec="seconds"),
                                          "selesai": selesai.isoformat(timespec="seconds")})
        batas = max([selesai, *(item.selesai for item in aktif)]).isoformat(timespec="seconds")
        return sesi_id, batas


def _peminjaman_aktif(connection: sqlite3.Connection, peminjaman_id: int) -> sqlite3.Row:
    row = connection.execute(
        "SELECT id, kode_cari, peminjam, diambil_pada, aktif FROM peminjaman WHERE id = ?",
        (peminjaman_id,),
    ).fetchone()
    if row is None:
        raise PeminjamanTidakDitemukanError("Peminjaman tidak ditemukan.")
    if not row["aktif"]:
        raise TidakAdaPeminjamanAktifError("Peminjaman sudah ditutup.")
    return row


def muat_seed_jika_ruangan_kosong(
    connection: sqlite3.Connection, seed_dir: str | Path
) -> bool:
    """Muat seed bawaan satu kali, hanya bila database belum berisi ruangan."""
    directory = Path(seed_dir)
    with transaksi(connection):
        if connection.execute("SELECT 1 FROM ruangan LIMIT 1").fetchone():
            return False
        with (directory / "ruangan.csv").open(encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                kode = row["kode_ruangan"]
                connection.execute(
                    """INSERT INTO ruangan
                       (kode_cari, kode_ruangan, nama, gedung, jenis, kapasitas,
                        jenis_ac, perangkat_tayang)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (normalisasi_kode_ruangan(kode), kode, row["nama"], row["gedung"],
                     row["jenis"], int(row["kapasitas"]) if row["kapasitas"] else None,
                     row["jenis_ac"] or None, row["perangkat_tayang"] or None),
                )
        with (directory / "item_inventaris.csv").open(encoding="utf-8-sig", newline="") as file:
            for row in csv.DictReader(file):
                connection.execute(
                    """INSERT INTO item_inventaris (kode_cari, nama, jumlah)
                       VALUES (?, ?, ?)""",
                    (normalisasi_kode_ruangan(row["kode_ruangan"]), row["nama"],
                     int(row["jumlah"])),
                )
        for filename, jenis, has_class in (
            ("jadwal_kuliah.csv", "kuliah", True),
            ("kegiatan.csv", "kegiatan", False),
        ):
            with (directory / filename).open(encoding="utf-8-sig", newline="") as file:
                for row in csv.DictReader(file):
                    connection.execute(
                        """INSERT INTO jadwal
                           (kode_cari, jenis, judul, pengampu, kelas_peserta, mulai, selesai)
                           VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        (normalisasi_kode_ruangan(row["kode_ruangan"]), jenis, row["judul"],
                         row["pengampu"], row.get("kelas_peserta") if has_class else None,
                         row["mulai"], row["selesai"]),
                    )
    return True


def ambil_atk(
    connection: sqlite3.Connection,
    *,
    kode_cari: str,
    peminjam: str,
    catatan: str,
    diambil_pada: str,
    petugas_id: int,
    item_dibawa_ids: Sequence[int],
    sesi: Sequence[SesiPeminjamanInput],
) -> int:
    """Catat peminjaman baru dan seluruh snapshot dalam satu transaksi."""
    with transaksi(connection):
        peminjaman_id = _buat_peminjaman(
            connection,
            kode_cari=kode_cari,
            peminjam=peminjam,
            catatan=catatan,
            diambil_pada=diambil_pada,
            petugas_id=petugas_id,
            item_dibawa_ids=item_dibawa_ids,
            sesi=sesi,
            diserahkan_dari_id=None,
        )
        _catat_audit(
            connection,
            petugas_id=petugas_id,
            aksi="ambil",
            peminjaman_id=peminjaman_id,
            waktu=diambil_pada,
            detail={"peminjam": peminjam, "kode_cari": kode_cari},
        )
    return peminjaman_id


def batalkan_sesi(
    connection: sqlite3.Connection,
    *,
    peminjaman_id: int,
    peminjaman_sesi_id: int,
    alasan: str,
    dibatalkan_pada: str,
    petugas_id: int,
) -> str:
    """Batalkan sesi aktif dengan alasan; kembalikan batas baru dalam WIB."""
    with transaksi(connection):
        peminjaman = connection.execute(
            "SELECT aktif FROM peminjaman WHERE id = ?",
            (peminjaman_id,),
        ).fetchone()
        if peminjaman is None:
            raise PeminjamanTidakDitemukanError("Peminjaman tidak ditemukan.")
        if not peminjaman["aktif"]:
            raise StatusTidakSesuaiError("Sesi hanya dapat dibatalkan pada peminjaman aktif.")

        sesi_rows = connection.execute(
            """SELECT id, mulai, selesai, status, alasan_batal
               FROM peminjaman_sesi WHERE peminjaman_id = ? ORDER BY mulai, id""",
            (peminjaman_id,),
        ).fetchall()
        sesi_domain = tuple(
            SesiPeminjaman(
                peminjaman_sesi_id=row["id"],
                mulai=_waktu_dari_db(row["mulai"]),
                selesai=_waktu_dari_db(row["selesai"]),
                status=row["status"],
                alasan_batal=row["alasan_batal"],
            )
            for row in sesi_rows
        )
        sesi_baru = validasi_batalkan_sesi(
            peminjaman_sesi_id=peminjaman_sesi_id,
            sesi_peminjaman=sesi_domain,
            alasan=alasan,
            peminjaman_aktif=True,
        )
        target = next(
            sesi
            for sesi in sesi_baru
            if sesi.peminjaman_sesi_id == peminjaman_sesi_id
        )
        cursor = connection.execute(
            """UPDATE peminjaman_sesi
               SET status = 'dibatalkan', alasan_batal = ?, dibatalkan_pada = ?,
                   dibatalkan_oleh_id = ?
               WHERE id = ? AND peminjaman_id = ? AND status = 'aktif'""",
            (target.alasan_batal, dibatalkan_pada, petugas_id,
             peminjaman_sesi_id, peminjaman_id),
        )
        if cursor.rowcount != 1:
            raise StatusTidakSesuaiError("Sesi tidak aktif pada peminjaman ini.")

        _catat_audit(
            connection,
            petugas_id=petugas_id,
            aksi="batalkan_sesi",
            peminjaman_id=peminjaman_id,
            waktu=dibatalkan_pada,
            detail={"peminjaman_sesi_id": peminjaman_sesi_id, "alasan": alasan.strip()},
        )
        return _iso_wib(max(sesi.selesai for sesi in sesi_baru if sesi.status == "aktif"))


def serah_terima(
    connection: sqlite3.Connection,
    *,
    peminjaman_id: int,
    peminjam_baru: str,
    diambil_pada: str,
    petugas_id: int,
    item_dibawa_ids: Sequence[int],
    sesi_baru: Sequence[SesiPeminjamanInput],
    kondisi: str = "",
    catatan: str = "",
) -> tuple[int, int]:
    """Tutup peminjaman lama dan buka peminjaman baru secara atomik."""
    with transaksi(connection):
        lama = connection.execute(
            """SELECT id, kode_cari, peminjam, diambil_pada, aktif
               FROM peminjaman WHERE id = ?""",
            (peminjaman_id,),
        ).fetchone()
        if lama is None:
            raise PeminjamanTidakDitemukanError("Peminjaman tidak ditemukan.")
        if not lama["aktif"]:
            raise TidakAdaPeminjamanAktifError("Peminjaman sudah ditutup.")

        seluruh_item = _item_ids(connection, lama["kode_cari"])
        dibawa = set(item_dibawa_ids)
        _validasi_item_dan_catatan(
            seluruh_item,
            dibawa,
            catatan=catatan,
        )
        kelengkapan_lama = hitung_kelengkapan(seluruh_item, dibawa)

        cursor = connection.execute(
            """UPDATE peminjaman
               SET aktif = 0, waktu_kembali = ?, dicatat_tutup_pada = ?,
                   petugas_tutup_id = ?, cara_tutup = 'serah_terima',
                   kondisi = ?, kelengkapan = ?, catatan_tutup = ?
               WHERE id = ? AND aktif = 1""",
            (diambil_pada, diambil_pada, petugas_id, kondisi, kelengkapan_lama,
             catatan, peminjaman_id),
        )
        if cursor.rowcount != 1:
            raise TidakAdaPeminjamanAktifError("Peminjaman aktif tidak ditemukan.")

        _simpan_checklist(
            connection,
            peminjaman_id=peminjaman_id,
            semua_item=seluruh_item,
            item_terpilih=dibawa,
            tahap="tutup",
        )
        _catat_audit(
            connection,
            petugas_id=petugas_id,
            aksi="serah_terima_tutup",
            peminjaman_id=peminjaman_id,
            waktu=diambil_pada,
            detail={"kelengkapan": kelengkapan_lama, "catatan": catatan},
        )

        peminjaman_baru_id = _buat_peminjaman(
            connection,
            kode_cari=lama["kode_cari"],
            peminjam=peminjam_baru,
            catatan=catatan,
            diambil_pada=diambil_pada,
            petugas_id=petugas_id,
            item_dibawa_ids=tuple(dibawa),
            sesi=sesi_baru,
            diserahkan_dari_id=peminjaman_id,
        )
        _catat_audit(
            connection,
            petugas_id=petugas_id,
            aksi="serah_terima_ambil",
            peminjaman_id=peminjaman_baru_id,
            waktu=diambil_pada,
            detail={"peminjam_lama": lama["peminjam"], "peminjam_baru": peminjam_baru},
        )
    return peminjaman_id, peminjaman_baru_id


def _buat_peminjaman(
    connection: sqlite3.Connection,
    *,
    kode_cari: str,
    peminjam: str,
    catatan: str,
    diambil_pada: str,
    petugas_id: int,
    item_dibawa_ids: Sequence[int],
    sesi: Sequence[SesiPeminjamanInput],
    diserahkan_dari_id: int | None,
) -> int:
    ruangan = connection.execute(
        "SELECT kode_ruangan FROM ruangan WHERE kode_cari = ? AND aktif = 1", (kode_cari,)
    ).fetchone()
    if ruangan is None:
        raise RuanganTidakDitemukanError("Kode ruangan tidak ditemukan.")

    aktif = connection.execute(
        "SELECT id, peminjam FROM peminjaman WHERE kode_cari = ? AND aktif = 1",
        (kode_cari,),
    ).fetchone()
    if aktif is not None:
        raise RuanganSedangDipinjamError(
            f"Ruangan {ruangan['kode_ruangan']} sedang dipinjam oleh {aktif['peminjam']}. "
            "Lakukan kembali atau serah terima terlebih dahulu."
        )
    titipan = connection.execute(
        """SELECT id FROM peminjaman
           WHERE kode_cari = ? AND cara_tutup = 'titip_security'
             AND diterima_baak_pada IS NULL LIMIT 1""",
        (kode_cari,),
    ).fetchone()
    if titipan is not None:
        raise RuanganDititipSecurityError("Paket masih dititipkan di security.")
    if not peminjam.strip():
        raise ValidasiGagalError("Peminjam wajib diisi.")
    if not sesi:
        raise ValidasiGagalError("Peminjaman harus mencakup minimal satu sesi.")

    seluruh_item = _item_ids(connection, kode_cari)
    dibawa = set(item_dibawa_ids)
    _validasi_item_dan_catatan(seluruh_item, dibawa, catatan=catatan)
    cursor = connection.execute(
        """INSERT INTO peminjaman
           (kode_cari, peminjam, catatan_ambil, diambil_pada, petugas_ambil_id,
            diserahkan_dari_id, aktif)
           VALUES (?, ?, ?, ?, ?, ?, 1)""",
        (kode_cari, peminjam.strip(), catatan, diambil_pada,
         petugas_id, diserahkan_dari_id),
    )
    new_id = cursor.lastrowid
    _simpan_checklist(
        connection,
        peminjaman_id=new_id,
        semua_item=seluruh_item,
        item_terpilih=dibawa,
        tahap="ambil",
    )
    for sesi_input in sesi:
        _simpan_sesi(connection, peminjaman_id=new_id, sesi=sesi_input, kode_cari=kode_cari)
    return new_id


def _simpan_sesi(
    connection: sqlite3.Connection,
    *,
    peminjaman_id: int,
    sesi: SesiPeminjamanInput,
    kode_cari: str,
) -> None:
    if sesi.jadwal_id is not None:
        jadwal = connection.execute(
            """SELECT jenis, judul, pengampu, kelas_peserta, mulai, selesai
               FROM jadwal WHERE id = ? AND kode_cari = ?
                 AND aktif = 1 AND no_class = 0""",
            (sesi.jadwal_id, kode_cari),
        ).fetchone()
        if jadwal is None:
            raise ValidasiGagalError("Sesi jadwal tidak ditemukan untuk ruangan ini.")
        nilai = (
            peminjaman_id, sesi.jadwal_id, jadwal["judul"], jadwal["pengampu"],
            jadwal["kelas_peserta"], jadwal["mulai"], jadwal["selesai"], sesi.penanda,
        )
    else:
        if not sesi.mulai or not sesi.selesai or not sesi.keterangan or not sesi.keterangan.strip():
            raise ValidasiGagalError("Sesi manual memerlukan waktu dan keterangan.")
        nilai = (
            peminjaman_id, None, sesi.keterangan.strip(), "", None,
            sesi.mulai, sesi.selesai, sesi.penanda,
        )
    connection.execute(
        """INSERT INTO peminjaman_sesi
           (peminjaman_id, jadwal_id, judul, pengampu, kelas_peserta, mulai, selesai, penanda)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        nilai,
    )


def _item_ids(connection: sqlite3.Connection, kode_cari: str) -> set[int]:
    rows = connection.execute(
        "SELECT id FROM item_inventaris WHERE kode_cari = ? AND aktif = 1 AND jumlah > 0 ORDER BY id", (kode_cari,)
    ).fetchall()
    return {row["id"] for row in rows}


def _validasi_item_dan_catatan(
    seluruh_item: set[int], item_terpilih: set[int], *, catatan: str,
    pengembali: str | None = None, periksa_pengembali: bool = False,
) -> None:
    if not item_terpilih.issubset(seluruh_item):
        raise ValidasiGagalError("Checklist berisi item yang bukan milik ruangan ini.")
    if perlu_catatan(
        seluruh_item, item_terpilih, pengembali=pengembali,
        periksa_pengembali=periksa_pengembali,
    ) and not catatan.strip():
        raise ValidasiGagalError(
            "Catatan wajib jika ada item yang tidak dibawa atau pengembali tidak diketahui."
        )


def _simpan_checklist(
    connection: sqlite3.Connection,
    *,
    peminjaman_id: int,
    semua_item: set[int],
    item_terpilih: set[int],
    tahap: str,
) -> None:
    connection.executemany(
        """INSERT INTO item_checklist (peminjaman_id, item_id, tahap, dicentang)
           VALUES (?, ?, ?, ?)""",
        [
            (peminjaman_id, item_id, tahap, int(item_id in item_terpilih))
            for item_id in sorted(semua_item)
        ],
    )


def _catat_audit(
    connection: sqlite3.Connection,
    *,
    petugas_id: int,
    aksi: str,
    peminjaman_id: int | None,
    waktu: str,
    detail: dict[str, object],
) -> None:
    connection.execute(
        """INSERT INTO audit_log (waktu, petugas_id, aksi, peminjaman_id, detail)
           VALUES (?, ?, ?, ?, ?)""",
        (waktu, petugas_id, aksi, peminjaman_id,
         json.dumps(detail, ensure_ascii=False, sort_keys=True)),
    )


def _waktu_dari_db(nilai: str) -> datetime:
    try:
        hasil = datetime.fromisoformat(nilai)
        pastikan_waktu_wib(hasil)
        return hasil.astimezone(WIB)
    except (TypeError, ValueError) as exc:
        raise ValidasiGagalError("Waktu sesi di database tidak valid.") from exc


def _iso_wib(nilai: datetime) -> str:
    pastikan_waktu_wib(nilai)
    return nilai.astimezone(WIB).isoformat(timespec="seconds")
