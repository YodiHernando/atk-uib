"""Tes repository memakai SQLite sementara, tidak pernah database aplikasi."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from core.errors import SesiTerakhirAktifError, StatusTidakSesuaiError
from db.database import connect_database, initialize_database
from db.repository import (
    SesiPeminjamanInput,
    ambil_atk,
    batalkan_sesi,
    hapus_permanen_peminjaman,
    serah_terima,
)


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        database_path = Path(self.temp_dir.name) / "atk_test.db"
        self.connection = connect_database(database_path)
        initialize_database(self.connection)
        self.connection.execute(
            """INSERT INTO petugas (id, username, nama, password_hash, dibuat_pada)
               VALUES (1, 'petugas', 'Petugas Uji', 'hash-uji',
                       '2026-11-26T17:00:00+07:00')"""
        )
        self.connection.execute(
            """INSERT INTO ruangan
               (kode_cari, kode_ruangan, nama, gedung, jenis)
               VALUES ('A408', 'A408', 'Ruang A408', 'A', 'Ruangan Biasa')"""
        )
        self.connection.execute(
            """INSERT INTO item_inventaris (id, kode_cari, nama, jumlah)
               VALUES (1, 'A408', 'Remote AC', 1)"""
        )
        self.connection.executemany(
            """INSERT INTO jadwal
               (id, kode_cari, jenis, judul, pengampu, kelas_peserta, mulai, selesai)
               VALUES (?, 'A408', 'kuliah', ?, ?, '1SIMD', ?, ?)""",
            [
                (12, "Desain Interaksi", "Genta",
                 "2026-11-26T18:00:00+07:00", "2026-11-26T20:00:00+07:00"),
                (13, "Arsikom", "Jaslina",
                 "2026-11-26T20:00:00+07:00", "2026-11-26T22:00:00+07:00"),
            ],
        )

    def tearDown(self):
        self.connection.close()
        self.temp_dir.cleanup()

    def buat_peminjaman_awal(self, *, dua_sesi=False) -> int:
        sesi = [SesiPeminjamanInput(jadwal_id=12, penanda="pasti")]
        if dua_sesi:
            sesi.append(SesiPeminjamanInput(jadwal_id=13, penanda="tambahan"))
        return ambil_atk(
            self.connection,
            kode_cari="A408",
            peminjam="2101234",
            catatan="",
            diambil_pada="2026-11-26T18:00:00+07:00",
            petugas_id=1,
            item_dibawa_ids=[1],
            sesi=sesi,
        )

    def test_unique_index_menolak_dua_peminjaman_aktif_per_ruangan(self):
        self.buat_peminjaman_awal()

        with self.assertRaises(sqlite3.IntegrityError):
            self.connection.execute(
                """INSERT INTO peminjaman
                   (kode_cari, peminjam, diambil_pada, petugas_ambil_id, aktif)
                   VALUES ('A408', 'Orang Kedua', '2026-11-26T19:00:00+07:00', 1, 1)"""
            )

    def test_sesi_aktif_terakhir_tidak_dapat_dibatalkan(self):
        peminjaman_id = self.buat_peminjaman_awal()

        with self.assertRaises(SesiTerakhirAktifError):
            batalkan_sesi(
                self.connection,
                peminjaman_id=peminjaman_id,
                peminjaman_sesi_id=1,
                alasan="No Class",
                dibatalkan_pada="2026-11-26T19:00:00+07:00",
                petugas_id=1,
            )

        sesi = self.connection.execute(
            "SELECT status FROM peminjaman_sesi WHERE id = 1"
        ).fetchone()
        self.assertEqual(sesi["status"], "aktif")

    def test_hapus_permanen_menghapus_transaksi_dan_menyimpan_audit(self):
        peminjaman_id = self.buat_peminjaman_awal()
        self.connection.execute(
            """UPDATE peminjaman SET aktif = 0, waktu_kembali = ?,
               dicatat_tutup_pada = ?, petugas_tutup_id = 1, cara_tutup = 'kembali',
               pengembali = 'Mahasiswa', kondisi = 'Baik', kelengkapan = 'Lengkap',
               catatan_tutup = '' WHERE id = ?""",
            ("2026-11-26T20:00:00+07:00", "2026-11-26T20:00:01+07:00", peminjaman_id),
        )

        hapus_permanen_peminjaman(
            self.connection, peminjaman_id=peminjaman_id,
            alasan="Entri transaksi salah", waktu="2026-11-26T20:01:00+07:00",
            petugas_id=1,
        )

        self.assertIsNone(self.connection.execute(
            "SELECT id FROM peminjaman WHERE id = ?", (peminjaman_id,)
        ).fetchone())
        self.assertEqual(self.connection.execute(
            "SELECT COUNT(*) FROM peminjaman_sesi WHERE peminjaman_id = ?", (peminjaman_id,)
        ).fetchone()[0], 0)
        self.assertEqual(self.connection.execute(
            "SELECT COUNT(*) FROM item_checklist WHERE peminjaman_id = ?", (peminjaman_id,)
        ).fetchone()[0], 0)
        audit = self.connection.execute(
            "SELECT aksi, peminjaman_id, detail FROM audit_log ORDER BY id DESC LIMIT 1"
        ).fetchone()
        self.assertEqual(audit["aksi"], "hapus_permanen_peminjaman")
        self.assertIsNone(audit["peminjaman_id"])
        self.assertIn(f'"peminjaman_id_dihapus": {peminjaman_id}', audit["detail"])
        audit_lama = self.connection.execute(
            "SELECT detail FROM audit_log WHERE aksi = 'ambil'"
        ).fetchone()
        self.assertEqual(audit_lama["detail"], f'{{"data_transaksi_dihapus": {peminjaman_id}}}')

    def test_hapus_permanen_menolak_peminjaman_aktif(self):
        peminjaman_id = self.buat_peminjaman_awal()
        with self.assertRaises(StatusTidakSesuaiError):
            hapus_permanen_peminjaman(
                self.connection, peminjaman_id=peminjaman_id,
                alasan="Entri salah", waktu="2026-11-26T19:00:00+07:00",
                petugas_id=1,
            )
        self.assertIsNotNone(self.connection.execute(
            "SELECT id FROM peminjaman WHERE id = ?", (peminjaman_id,)
        ).fetchone())

    def test_batalkan_sesi_mengembalikan_batas_aktif_yang_baru(self):
        peminjaman_id = self.buat_peminjaman_awal(dua_sesi=True)

        batas = batalkan_sesi(
            self.connection,
            peminjaman_id=peminjaman_id,
            peminjaman_sesi_id=2,
            alasan="No Class",
            dibatalkan_pada="2026-11-26T19:00:00+07:00",
            petugas_id=1,
        )

        self.assertEqual(batas, "2026-11-26T20:00:00+07:00")
        sesi = self.connection.execute(
            "SELECT status, alasan_batal FROM peminjaman_sesi WHERE id = 2"
        ).fetchone()
        self.assertEqual(tuple(sesi), ("dibatalkan", "No Class"))

    def test_serah_terima_berhasil_menutup_dan_membuka_peminjaman(self):
        peminjaman_lama = self.buat_peminjaman_awal()

        id_lama, id_baru = serah_terima(
            self.connection,
            peminjaman_id=peminjaman_lama,
            peminjam_baru="Nama Dosen",
            diambil_pada="2026-11-26T19:00:00+07:00",
            petugas_id=1,
            item_dibawa_ids=[1],
            sesi_baru=[SesiPeminjamanInput(jadwal_id=13, penanda="pasti")],
        )

        self.assertEqual(id_lama, peminjaman_lama)
        self.assertNotEqual(id_baru, id_lama)
        peminjaman_lama_row = self.connection.execute(
            "SELECT aktif, cara_tutup, kelengkapan FROM peminjaman WHERE id = ?",
            (id_lama,),
        ).fetchone()
        peminjaman_baru_row = self.connection.execute(
            "SELECT aktif, peminjam, diserahkan_dari_id FROM peminjaman WHERE id = ?",
            (id_baru,),
        ).fetchone()
        self.assertEqual(tuple(peminjaman_lama_row), (0, "serah_terima", "Lengkap"))
        self.assertEqual(tuple(peminjaman_baru_row), (1, "Nama Dosen", id_lama))

    def test_serah_terima_gagal_di_tengah_tidak_menyisakan_data_parsial(self):
        peminjaman_lama = self.buat_peminjaman_awal()

        with self.assertRaises(sqlite3.IntegrityError):
            serah_terima(
                self.connection,
                peminjaman_id=peminjaman_lama,
                peminjam_baru="Nama Dosen",
                diambil_pada="2026-11-26T19:00:00+07:00",
                petugas_id=1,
                item_dibawa_ids=[1],
                sesi_baru=[SesiPeminjamanInput(jadwal_id=13, penanda="penanda_tidak_valid")],
            )

        row = self.connection.execute(
            "SELECT aktif, cara_tutup, waktu_kembali FROM peminjaman WHERE id = ?",
            (peminjaman_lama,),
        ).fetchone()
        self.assertEqual(tuple(row), (1, None, None))
        count = self.connection.execute("SELECT COUNT(*) FROM peminjaman").fetchone()[0]
        audit_count = self.connection.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
        checklist_count = self.connection.execute(
            "SELECT COUNT(*) FROM item_checklist"
        ).fetchone()[0]
        self.assertEqual(count, 1)
        self.assertEqual(audit_count, 1)
        self.assertEqual(checklist_count, 1)


if __name__ == "__main__":
    unittest.main()
