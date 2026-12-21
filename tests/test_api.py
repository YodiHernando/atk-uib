"""Tes endpoint MVP dengan TestClient dan database sementara."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, time
import tempfile
import unittest
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from backend.main import create_app
from config import NAMA_COOKIE_LOGIN
from core.kode_ruangan import normalisasi_kode_ruangan
from db.database import connect_database, initialize_database


WIB = ZoneInfo("Asia/Jakarta")


class APITests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "api_test.sqlite3"
        connection = connect_database(self.database_path)
        initialize_database(connection)
        connection.execute(
            """INSERT INTO ruangan
               (kode_cari, kode_ruangan, nama, gedung, jenis, kapasitas)
               VALUES (?, 'A408', 'Ruang A408', 'A', 'Ruangan Biasa', 40)""",
            (normalisasi_kode_ruangan("A408"),),
        )
        connection.execute(
            """INSERT INTO item_inventaris (kode_cari, nama, jumlah)
               VALUES ('A408', 'Remote AC', 1)"""
        )
        today = datetime.now(WIB).date()
        connection.execute(
            """INSERT INTO jadwal
               (kode_cari, jenis, judul, pengampu, kelas_peserta, mulai, selesai)
               VALUES ('A408', 'kuliah', 'Kelas Uji', 'Dosen Uji', '1SIMD', ?, ?)""",
            (
                datetime.combine(today, time(18), tzinfo=WIB).isoformat(timespec="seconds"),
                datetime.combine(today, time(20), tzinfo=WIB).isoformat(timespec="seconds"),
            ),
        )
        connection.close()
        self.app = create_app(self.database_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def setup_dan_login(self, client: TestClient) -> str:
        setup = client.post(
            "/api/auth/setup",
            json={"username": "baak", "nama": "Petugas BAAK", "password": "rahasia-123"},
        )
        self.assertEqual(setup.status_code, 201)
        login = client.post(
            "/api/auth/login",
            json={"username": "baak", "password": "rahasia-123"},
        )
        self.assertEqual(login.status_code, 200)
        self.last_set_cookie = login.headers.get("set-cookie", "")
        return client.cookies.get(NAMA_COOKIE_LOGIN)

    def payload_ambil(self):
        now = datetime.now(WIB).replace(microsecond=0)
        return {
            "kode_ruangan": "A408",
            "peminjam": "2101234",
            "catatan": "",
            "item_dibawa": [1],
            "jadwal_ids": [],
            "sesi_manual": {
                "mulai": now.isoformat(timespec="seconds"),
                "selesai": (now + timedelta(hours=1)).isoformat(timespec="seconds"),
                "keterangan": "Kelas pengganti",
            },
        }

    def test_setup_login_logout_dan_login_kembali(self):
        with TestClient(self.app) as client:
            self.assertEqual(client.get("/api/auth/status").json(), {"perlu_setup": True})
            protected = client.get("/api/auth/me")
            self.assertEqual(protected.status_code, 401)
            self.assertEqual(protected.json()["kode_error"], "TIDAK_LOGIN")

            token = self.setup_dan_login(client)
            self.assertTrue(token)
            self.assertEqual(client.get("/api/auth/status").json(), {"perlu_setup": False})
            self.assertEqual(
                client.get("/api/auth/me").json(),
                {"id": 1, "username": "baak", "nama": "Petugas BAAK"},
            )
            self.assertTrue(client.cookies.get(NAMA_COOKIE_LOGIN))
            self.assertIn("httponly", self.last_set_cookie.lower())
            self.assertIn("samesite=lax", self.last_set_cookie.lower())

            connection = connect_database(self.database_path)
            credential = connection.execute(
                "SELECT password_hash FROM petugas WHERE id = 1"
            ).fetchone()[0]
            session_hash = connection.execute(
                "SELECT token_hash FROM sesi_login WHERE petugas_id = 1"
            ).fetchone()[0]
            connection.close()
            self.assertTrue(credential.startswith("pbkdf2_sha256$"))
            self.assertNotIn("rahasia-123", credential)
            self.assertNotEqual(token, session_hash)

            logout = client.post("/api/auth/logout")
            self.assertEqual(logout.status_code, 200)
            self.assertEqual(client.get("/api/auth/me").status_code, 401)
            login_again = client.post(
                "/api/auth/login",
                json={"username": "baak", "password": "rahasia-123"},
            )
            self.assertEqual(login_again.status_code, 200)
            second_setup = client.post(
                "/api/auth/setup",
                json={"username": "petugas2", "nama": "Petugas Dua", "password": "rahasia-456"},
            )
            self.assertEqual(second_setup.status_code, 409)
            self.assertEqual(second_setup.json()["kode_error"], "AKUN_SUDAH_ADA")

    def test_login_gagal_memakai_error_contract(self):
        with TestClient(self.app) as client:
            self.setup_dan_login(client)
            gagal = client.post(
                "/api/auth/login", json={"username": "baak", "password": "salah"}
            )
            self.assertEqual(gagal.status_code, 401)
            self.assertEqual(
                set(gagal.json()),
                {"kode_error", "pesan"},
            )

    def test_cari_ruangan_memerlukan_login_dan_kode_tidak_dikenal_tidak_menyimpan(self):
        with TestClient(self.app) as client:
            belum_login = client.get("/api/ruangan/cari?kode=A408")
            self.assertEqual(belum_login.status_code, 401)
            self.setup_dan_login(client)

            ditemukan = client.get("/api/ruangan/cari?kode=a-408")
            self.assertEqual(ditemukan.status_code, 200)
            hasil = ditemukan.json()
            self.assertEqual(hasil["kode_ruangan"], "A408")
            self.assertEqual(hasil["status"], "Tersedia")
            self.assertEqual(hasil["inventaris"][0]["nama"], "Remote AC")
            self.assertIn("perlu_pilih_sesi", hasil)
            self.assertIn("jadwal_hari_ini", hasil)
            self.assertIn("waktu_sekarang", hasil)
            self.assertIn("cara_kembali_default", hasil)
            self.assertEqual(set(hasil["sesi_manual_default"]), {"mulai", "selesai"})

            tidak_ditemukan = client.get("/api/ruangan/cari?kode=ZZ999")
            self.assertEqual(tidak_ditemukan.status_code, 404)
            self.assertEqual(
                tidak_ditemukan.json()["kode_error"], "RUANGAN_TIDAK_DITEMUKAN"
            )
            connection = connect_database(self.database_path)
            jumlah = connection.execute("SELECT COUNT(*) FROM peminjaman").fetchone()[0]
            connection.close()
            self.assertEqual(jumlah, 0)

    def test_ambil_manual_menyimpan_peminjaman_sesi_dan_audit(self):
        with TestClient(self.app) as client:
            self.setup_dan_login(client)
            response = client.post("/api/ambil", json=self.payload_ambil())
            self.assertEqual(response.status_code, 201, response.text)
            body = response.json()
            self.assertEqual(body["kode_ruangan"], "A408")
            self.assertEqual(body["peminjam"], "2101234")
            self.assertEqual(body["sesi"][0]["penanda"], "tidak_terjadwal")

            ruangan = client.get("/api/ruangan/cari?kode=A408").json()
            self.assertEqual(ruangan["status"], "Dipinjam")
            self.assertEqual(ruangan["peminjaman_aktif"]["peminjam"], "2101234")

    def test_kode_tidak_dikenal_dan_sesi_tanpa_pilihan_tidak_menyimpan(self):
        with TestClient(self.app) as client:
            self.setup_dan_login(client)
            payload = self.payload_ambil()
            payload["kode_ruangan"] = "Z404"
            unknown = client.post("/api/ambil", json=payload)
            self.assertEqual(unknown.status_code, 404)

            payload = self.payload_ambil()
            payload["sesi_manual"] = None
            payload["jadwal_ids"] = [999]
            response = client.post("/api/ambil", json=payload)
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.json()["kode_error"], "VALIDASI_GAGAL")

            connection = connect_database(self.database_path)
            jumlah = connection.execute("SELECT COUNT(*) FROM peminjaman").fetchone()[0]
            connection.close()
            self.assertEqual(jumlah, 0)

    def test_dua_ambil_serentak_hanya_satu_yang_berhasil(self):
        with TestClient(self.app) as client:
            token = self.setup_dan_login(client)
            payload = self.payload_ambil()

            def kirim_ambil():
                return client.post(
                    "/api/ambil",
                    json=payload,
                    headers={"Cookie": f"{NAMA_COOKIE_LOGIN}={token}"},
                )

            with ThreadPoolExecutor(max_workers=2) as pool:
                responses = list(pool.map(lambda _index: kirim_ambil(), range(2)))

            self.assertEqual(sorted(response.status_code for response in responses), [201, 409])
            self.assertTrue(
                all(response.json().get("kode_error") == "RUANGAN_SEDANG_DIPINJAM"
                    for response in responses if response.status_code == 409)
            )
            connection = connect_database(self.database_path)
            count = connection.execute(
                "SELECT COUNT(*) FROM peminjaman WHERE kode_cari = 'A408' AND aktif = 1"
            ).fetchone()[0]
            connection.close()
            self.assertEqual(count, 1)

    def _buat_peminjaman_aktif(self, client):
        self.setup_dan_login(client)
        response = client.post("/api/ambil", json=self.payload_ambil())
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["peminjaman_id"]

    def test_detail_peminjaman_menampilkan_sesi_inventaris_dan_batas(self):
        with TestClient(self.app) as client:
            pinjam_id = self._buat_peminjaman_aktif(client)
            response = client.get(f"/api/peminjaman/{pinjam_id}")
            self.assertEqual(response.status_code, 200, response.text)
            body = response.json()
            self.assertEqual(body["peminjam"], "2101234")
            self.assertTrue(body["aktif"])
            self.assertEqual(body["inventaris"][0]["dibawa"], 1)
            self.assertEqual(body["sesi"][0]["status"], "aktif")
            self.assertIsNotNone(body["batas_belum_kembali"])
            self.assertEqual(client.get("/api/peminjaman/999").status_code, 404)

    def test_kembali_memvalidasi_pengembali_dan_menutup_peminjaman(self):
        with TestClient(self.app) as client:
            pinjam_id = self._buat_peminjaman_aktif(client)
            url = f"/api/peminjaman/{pinjam_id}/kembali"
            invalid = client.post(url, json={"item_diterima": [1]})
            self.assertEqual(invalid.status_code, 422)
            self.assertIn("catatan", invalid.json()["pesan"].lower())
            response = client.post(url, json={
                "item_diterima": [1], "pengembali": "", "cara": "kembali",
                "catatan": "Ditemukan di meja BAAK",
            })
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["kelengkapan"], "Lengkap")
            self.assertFalse(client.get(f"/api/peminjaman/{pinjam_id}").json()["aktif"])

    def test_hapus_permanen_hanya_untuk_peminjaman_tertutup_dan_mengosongkan_riwayat(self):
        with TestClient(self.app) as client:
            pinjam_id = self._buat_peminjaman_aktif(client)
            url = f"/api/peminjaman/{pinjam_id}"
            aktif = client.request("DELETE", url, json={"alasan": "Entri salah"})
            self.assertEqual(aktif.status_code, 409)

            tutup = client.post(f"{url}/kembali", json={
                "item_diterima": [1], "pengembali": "Mahasiswa", "cara": "kembali",
                "catatan": "Paket dikembalikan",
            })
            self.assertEqual(tutup.status_code, 200, tutup.text)

            deleted = client.request("DELETE", url, json={"alasan": "Entri transaksi salah"})
            self.assertEqual(deleted.status_code, 200, deleted.text)
            self.assertEqual(deleted.json()["peminjaman_id"], pinjam_id)
            self.assertIn("audit", deleted.json()["pesan"])
            history = client.get("/api/riwayat", params={"kode": "A408"})
            self.assertEqual(history.status_code, 200, history.text)
            self.assertEqual(history.json()["jumlah"], 0)

            connection = connect_database(self.database_path)
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM audit_log WHERE aksi = 'hapus_permanen_peminjaman'"
            ).fetchone()[0], 1)
            self.assertEqual(connection.execute(
                "SELECT COUNT(*) FROM audit_log WHERE peminjaman_id = ?", (pinjam_id,)
            ).fetchone()[0], 0)
            connection.close()

    def test_serah_terima_menutup_lama_dan_membuka_baru(self):
        with TestClient(self.app) as client:
            lama_id = self._buat_peminjaman_aktif(client)
            now = datetime.now(WIB).replace(microsecond=0)
            response = client.post(f"/api/peminjaman/{lama_id}/serah-terima", json={
                "peminjam_baru": "Nama Dosen", "item_dibawa": [1], "jadwal_ids": [],
                "sesi_manual": {"mulai": (now + timedelta(hours=2)).isoformat(),
                                "selesai": (now + timedelta(hours=3)).isoformat(),
                                "keterangan": "Kelas pengganti"},
            })
            self.assertEqual(response.status_code, 201, response.text)
            lama = client.get(f"/api/peminjaman/{lama_id}").json()
            baru = client.get(f"/api/peminjaman/{response.json()['peminjaman_baru_id']}").json()
            self.assertFalse(lama["aktif"])
            self.assertEqual(lama["cara_tutup"], "serah_terima")
            self.assertTrue(baru["aktif"])
            self.assertEqual(baru["peminjam"], "Nama Dosen")

    def test_koreksi_waktu_valid_menutup_dan_waktu_masa_depan_ditolak(self):
        with TestClient(self.app) as client:
            pinjam_id = self._buat_peminjaman_aktif(client)
            detail = client.get(f"/api/peminjaman/{pinjam_id}").json()
            waktu_ambil = detail["diambil_pada"]
            future = (datetime.now(WIB) + timedelta(hours=1)).replace(microsecond=0).isoformat()
            url = f"/api/peminjaman/{pinjam_id}/koreksi"
            payload = {"waktu_kembali": future, "item_diterima": [1],
                       "pengembali": "Mahasiswa", "alasan": "Lupa mencatat pengembalian"}
            self.assertEqual(client.post(url, json=payload).status_code, 422)
            payload["waktu_kembali"] = waktu_ambil
            response = client.post(url, json=payload)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["penanda"], "Dikoreksi")

    def test_tutup_hilang_mengembalikan_ruangan_tersedia_dan_menyimpan_alasan(self):
        with TestClient(self.app) as client:
            pinjam_id = self._buat_peminjaman_aktif(client)
            url = f"/api/peminjaman/{pinjam_id}/hilang"
            self.assertEqual(client.post(url, json={"item_diterima": [], "alasan": "kurang"}).status_code, 422)
            response = client.post(url, json={
                "item_diterima": [],
                "alasan": "Remote sudah dicari dan ditanyakan kepada peminjam.",
            })
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["status_ruangan"], "Tersedia")
            self.assertEqual(client.get("/api/ruangan/cari?kode=A408").json()["status"], "Tersedia")

    def test_tambah_dan_batalkan_sesi_memperbarui_batas(self):
        with TestClient(self.app) as client:
            pinjam_id = self._buat_peminjaman_aktif(client)
            now = datetime.now(WIB).replace(microsecond=0)
            add = client.post(f"/api/peminjaman/{pinjam_id}/tambah-sesi", json={
                "sesi_manual": {"mulai": (now + timedelta(hours=2)).isoformat(),
                                "selesai": (now + timedelta(hours=3)).isoformat(),
                                "keterangan": "Sesi tambahan"},
            })
            self.assertEqual(add.status_code, 201, add.text)
            detail = client.get(f"/api/peminjaman/{pinjam_id}").json()
            sesi_awal = detail["sesi"][0]["id"]
            cancel = client.post(f"/api/peminjaman/{pinjam_id}/batalkan-sesi", json={
                "peminjaman_sesi_id": sesi_awal, "alasan": "Jadwal kelas berubah",
            })
            self.assertEqual(cancel.status_code, 200, cancel.text)
            self.assertEqual(detail["sesi"][1]["selesai"], cancel.json()["batas_belum_kembali"])
            detail_baru = client.get(f"/api/peminjaman/{pinjam_id}").json()
            self.assertEqual(detail_baru["sesi"][0]["status"], "dibatalkan")
            terakhir = detail_baru["sesi"][1]["id"]
            last_cancel = client.post(f"/api/peminjaman/{pinjam_id}/batalkan-sesi", json={
                "peminjaman_sesi_id": terakhir, "alasan": "Tidak jadi kelas",
            })
            self.assertEqual(last_cancel.status_code, 409)

    def test_daftar_aktif_dan_riwayat_mengurutkan_transaksi_terbaru(self):
        with TestClient(self.app) as client:
            first = self._buat_peminjaman_aktif(client)
            close = client.post(f"/api/peminjaman/{first}/kembali", json={
                "item_diterima": [1], "pengembali": "Mahasiswa", "cara": "kembali",
                "catatan": "Diterima lengkap",
            })
            self.assertEqual(close.status_code, 200, close.text)
            response = client.post("/api/ambil", json=self.payload_ambil())
            self.assertEqual(response.status_code, 201, response.text)
            second = response.json()["peminjaman_id"]
            active = client.get("/api/peminjaman/aktif").json()
            self.assertEqual(active["jumlah"], 1)
            self.assertEqual(active["peminjaman"][0]["id"], second)
            history = client.get("/api/riwayat?kode=a-408").json()
            self.assertEqual(history["peminjam_terakhir"], "2101234")
            self.assertEqual([p["id"] for p in history["peminjaman"]], [second, first])

    def test_titipan_hanya_bisa_diterima_dengan_konfirmasi_dan_membebaskan_ruangan(self):
        with TestClient(self.app) as client:
            pinjam_id = self._buat_peminjaman_aktif(client)
            closed = client.post(f"/api/peminjaman/{pinjam_id}/kembali", json={
                "item_diterima": [1], "pengembali": "", "cara": "titip_security",
                "catatan": "Dititip di pos security",
            })
            self.assertEqual(closed.status_code, 200, closed.text)
            self.assertEqual(client.get("/api/titipan").json()["jumlah"], 1)
            url = f"/api/titipan/{pinjam_id}/diterima-baak"
            self.assertEqual(client.post(url, json={"sudah_diperiksa": False}).status_code, 422)
            received = client.post(url, json={"sudah_diperiksa": True})
            self.assertEqual(received.status_code, 200, received.text)
            self.assertEqual(client.get("/api/titipan").json()["jumlah"], 0)
            self.assertEqual(client.get("/api/ruangan/cari?kode=A408").json()["status"], "Tersedia")
            self.assertEqual(client.post(url, json={"sudah_diperiksa": True}).status_code, 409)

    def test_jadwal_menandai_bentrok_dan_laporan_csv_memiliki_bom(self):
        with TestClient(self.app) as client:
            self.setup_dan_login(client)
            connection = connect_database(self.database_path)
            today = datetime.now(WIB).date()
            connection.execute(
                """INSERT INTO jadwal (kode_cari, jenis, judul, pengampu, kelas_peserta, mulai, selesai)
                   VALUES ('A408', 'kuliah', 'Kelas Bentrok', 'Dosen Dua', '2SIMD', ?, ?)""",
                (datetime.combine(today, time(19), tzinfo=WIB).isoformat(timespec="seconds"),
                 datetime.combine(today, time(21), tzinfo=WIB).isoformat(timespec="seconds")),
            )
            connection.commit()
            connection.close()
            schedule = client.get(f"/api/jadwal?tanggal={today.isoformat()}")
            self.assertEqual(schedule.status_code, 200, schedule.text)
            self.assertEqual(sum(row["bentrok"] for row in schedule.json()["jadwal"]), 2)
            now = datetime.now(WIB).replace(microsecond=0)
            take = client.post("/api/ambil", json={
                "kode_ruangan": "A408", "peminjam": "2101234", "item_dibawa": [1],
                "jadwal_ids": [], "sesi_manual": {
                    "mulai": now.isoformat(), "selesai": (now + timedelta(hours=1)).isoformat(),
                    "keterangan": "Kelas pengganti",
                },
            })
            self.assertEqual(take.status_code, 201, take.text)
            pinjam_id = take.json()["peminjaman_id"]
            client.post(f"/api/peminjaman/{pinjam_id}/kembali", json={
                "item_diterima": [1], "pengembali": "Mahasiswa", "cara": "kembali",
                "catatan": "Diterima lengkap",
            })
            report = client.get(f"/api/laporan.csv?mulai={today.isoformat()}&sampai={today.isoformat()}")
            self.assertEqual(report.status_code, 200, report.text)
            self.assertTrue(report.content.startswith(b"\xef\xbb\xbf"))
            self.assertIn("tanggal_ambil,kode_ruangan,peminjam,sesi".encode(), report.content)
            self.assertIn(b"A408", report.content)
            self.assertEqual(client.get(f"/api/laporan.csv?mulai={today.isoformat()}&sampai=2020-01-01").status_code, 422)


if __name__ == "__main__":
    unittest.main()
