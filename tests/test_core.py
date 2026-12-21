"""Tes aturan domain murni ATK UIB."""

import unittest
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from core.errors import (
    SesiBentrokError,
    SesiTerakhirAktifError,
    StatusTidakSesuaiError,
    ValidasiGagalError,
    WaktuTidakValidError,
)
from core.kelengkapan import hitung_kelengkapan, perlu_catatan
from core.kode_ruangan import normalisasi_kode_ruangan
from core.koreksi import validasi_waktu_koreksi
from core.sesi import (
    SesiJadwal,
    batalkan_sesi,
    buat_sesi_manual,
    cari_sesi_bentrok,
    tentukan_sesi,
    validasi_sesi_tidak_bentrok,
)
from core.status import (
    SesiPeminjaman,
    StatusATK,
    hitung_batas_belum_kembali,
    hitung_status_atk,
)


WIB = ZoneInfo("Asia/Jakarta")
TANGGAL = (2026, 11, 26)


def waktu(jam: int, menit: int = 0) -> datetime:
    return datetime(*TANGGAL, jam, menit, tzinfo=WIB)


def sesi_jadwal(
    jadwal_id: int, judul: str, mulai: datetime, selesai: datetime, jenis: str = "kuliah"
) -> SesiJadwal:
    return SesiJadwal(
        jadwal_id=jadwal_id,
        jenis=jenis,
        judul=judul,
        pengampu="Dosen",
        mulai=mulai,
        selesai=selesai,
        kelas_peserta="1SIMD" if jenis == "kuliah" else None,
    )


class NormalisasiKodeRuanganTests(unittest.TestCase):
    def test_spasi_tanda_hubung_dan_huruf_kecil_dinormalisasi(self):
        self.assertEqual(normalisasi_kode_ruangan(" a-408 "), "A408")
        self.assertEqual(normalisasi_kode_ruangan("A 408"), "A408")

    def test_kode_ruangan_non_teks_ditolak(self):
        with self.assertRaises(TypeError):
            normalisasi_kode_ruangan(408)  # type: ignore[arg-type]


class StatusATKTests(unittest.TestCase):
    def status(self, sekarang: datetime) -> StatusATK:
        return hitung_status_atk(
            ada_peminjaman_aktif=True,
            ada_titipan_belum_diterima=False,
            sekarang=sekarang,
            batas_belum_kembali=waktu(20),
        )

    def test_status_dipinjam_sampai_batas_tepat(self):
        self.assertEqual(self.status(waktu(20)), StatusATK.DIPINJAM)

    def test_status_berubah_setelah_batas_dilewati(self):
        self.assertEqual(self.status(waktu(20, 1)), StatusATK.BELUM_KEMBALI)

    def test_titipan_mendapat_prioritas_status(self):
        hasil = hitung_status_atk(
            ada_peminjaman_aktif=False,
            ada_titipan_belum_diterima=True,
            sekarang=waktu(19),
            batas_belum_kembali=None,
        )
        self.assertEqual(hasil, StatusATK.DITITIP_SECURITY)

    def test_tanpa_peminjaman_atau_titipan_berstatus_tersedia(self):
        hasil = hitung_status_atk(
            ada_peminjaman_aktif=False,
            ada_titipan_belum_diterima=False,
            sekarang=waktu(19),
            batas_belum_kembali=None,
        )
        self.assertEqual(hasil, StatusATK.TERSEDIA)

    def test_peminjaman_aktif_wajib_memiliki_batas(self):
        with self.assertRaises(ValidasiGagalError):
            hitung_status_atk(
                ada_peminjaman_aktif=True,
                ada_titipan_belum_diterima=False,
                sekarang=waktu(19),
                batas_belum_kembali=None,
            )

    def test_batas_memakai_sesi_aktif_terakhir(self):
        sesi = [
            SesiPeminjaman(1, waktu(18), waktu(20)),
            SesiPeminjaman(2, waktu(20), waktu(22)),
            SesiPeminjaman(3, waktu(22), waktu(23), status="dibatalkan"),
        ]
        self.assertEqual(hitung_batas_belum_kembali(sesi), waktu(22))


class PenentuanSesiTests(unittest.TestCase):
    def test_jadwal_bentrok_menandai_kedua_sesi_dan_sesi_berurutan_tidak(self):
        pertama = sesi_jadwal(12, "Kelas A", waktu(18), waktu(20))
        kedua = sesi_jadwal(13, "Kegiatan B", waktu(19), waktu(21), "kegiatan")
        ketiga = sesi_jadwal(14, "Kelas C", waktu(21), waktu(22))
        self.assertEqual(cari_sesi_bentrok([pertama, kedua, ketiga]), {12, 13})

    def test_ambigu_di_pergantian_sesi_meminta_pilihan(self):
        pertama = sesi_jadwal(12, "Desain Interaksi", waktu(18), waktu(20))
        kedua = sesi_jadwal(13, "Arsikom", waktu(20), waktu(22))

        hasil = tentukan_sesi(
            sekarang=waktu(19, 58), sesi_kuliah=[pertama, kedua], kegiatan=[]
        )

        self.assertTrue(hasil.perlu_pilih_sesi)
        self.assertEqual(hasil.sesi_terpilih, ())
        self.assertEqual([item.jadwal_id for item in hasil.sesi_ambigu], [12, 13])

    def test_sesi_yang_sedang_berjalan_dipilih_pasti(self):
        pertama = sesi_jadwal(12, "Desain Interaksi", waktu(18), waktu(20))
        kedua = sesi_jadwal(13, "Arsikom", waktu(20), waktu(22))

        hasil = tentukan_sesi(
            sekarang=waktu(19, 45), sesi_kuliah=[pertama, kedua], kegiatan=[]
        )

        self.assertFalse(hasil.perlu_pilih_sesi)
        self.assertEqual(hasil.sesi_terpilih[0].sesi.jadwal_id, 12)
        self.assertEqual(hasil.sesi_terpilih[0].penanda, "pasti")

    def test_sesi_dalam_toleransi_dipilih_lebih_awal(self):
        mendatang = sesi_jadwal(12, "Desain Interaksi", waktu(18), waktu(20))

        hasil = tentukan_sesi(
            sekarang=waktu(17, 30), sesi_kuliah=[mendatang], kegiatan=[]
        )

        self.assertEqual(hasil.sesi_terpilih[0].penanda, "ambil_lebih_awal")

    def test_kegiatan_dicek_setelah_tidak_ada_kuliah_yang_cocok(self):
        acara = sesi_jadwal(
            31, "Rapat organisasi", waktu(18), waktu(20), jenis="kegiatan"
        )

        hasil = tentukan_sesi(
            sekarang=waktu(19), sesi_kuliah=[], kegiatan=[acara]
        )

        self.assertEqual(hasil.sesi_terpilih[0].sesi.jenis, "kegiatan")
        self.assertEqual(hasil.sesi_terpilih[0].penanda, "pasti")

    def test_jadwal_bentrok_memerlukan_pilihan(self):
        pertama = sesi_jadwal(12, "Kelas A", waktu(18), waktu(20))
        bentrok = sesi_jadwal(13, "Kegiatan B", waktu(19), waktu(21), "kegiatan")

        hasil = tentukan_sesi(
            sekarang=waktu(18, 30), sesi_kuliah=[pertama], kegiatan=[bentrok]
        )

        self.assertTrue(hasil.perlu_pilih_sesi)
        self.assertEqual(hasil.penyebab, "jadwal_bentrok")
        self.assertEqual(hasil.sesi_terpilih, ())

    def test_jadwal_di_luar_toleransi_tidak_dipilih_otomatis(self):
        mendatang = sesi_jadwal(12, "Desain Interaksi", waktu(18), waktu(20))

        hasil = tentukan_sesi(
            sekarang=waktu(16, 30), sesi_kuliah=[mendatang], kegiatan=[]
        )

        self.assertFalse(hasil.perlu_pilih_sesi)
        self.assertEqual(hasil.sesi_terpilih, ())

    def test_sesi_manual_default_ke_jam_tutup_dan_wajib_berketerangan(self):
        hasil = buat_sesi_manual(sekarang=waktu(19, 58), keterangan="Kelas pengganti")
        self.assertEqual(hasil.mulai, waktu(19, 58))
        self.assertEqual(hasil.selesai, waktu(22))
        self.assertEqual(hasil.penanda, "tidak_terjadwal")
        with self.assertRaises(ValidasiGagalError):
            buat_sesi_manual(sekarang=waktu(19), keterangan="  ")

    def test_tambah_sesi_menolak_bentrok_dan_menerima_sesi_berurutan(self):
        aktif = [SesiPeminjaman(1, waktu(18), waktu(20))]
        with self.assertRaises(SesiBentrokError):
            validasi_sesi_tidak_bentrok(
                mulai=waktu(19), selesai=waktu(21), sesi_aktif=aktif
            )
        validasi_sesi_tidak_bentrok(
            mulai=waktu(20), selesai=waktu(22), sesi_aktif=aktif
        )


class KoreksiWaktuTests(unittest.TestCase):
    def test_waktu_kembali_sama_dengan_waktu_ambil_diizinkan(self):
        hasil = validasi_waktu_koreksi(
            waktu_kembali=waktu(18), diambil_pada=waktu(18), sekarang=waktu(21)
        )
        self.assertEqual(hasil, waktu(18))
        self.assertEqual(hasil.tzinfo, WIB)

    def test_waktu_sebelum_ambil_ditolak(self):
        with self.assertRaises(WaktuTidakValidError):
            validasi_waktu_koreksi(
                waktu_kembali=waktu(17, 59),
                diambil_pada=waktu(18),
                sekarang=waktu(21),
            )

    def test_waktu_di_masa_depan_ditolak(self):
        with self.assertRaises(WaktuTidakValidError):
            validasi_waktu_koreksi(
                waktu_kembali=waktu(21, 1),
                diambil_pada=waktu(18),
                sekarang=waktu(21),
            )

    def test_waktu_tanpa_offset_ditolak(self):
        with self.assertRaises(WaktuTidakValidError):
            validasi_waktu_koreksi(
                waktu_kembali=datetime(2026, 11, 26, 19),
                diambil_pada=waktu(18),
                sekarang=waktu(21),
            )

    def test_waktu_dengan_offset_selain_wib_ditolak(self):
        with self.assertRaises(WaktuTidakValidError):
            validasi_waktu_koreksi(
                waktu_kembali=datetime(2026, 11, 26, 12, tzinfo=timezone.utc),
                diambil_pada=waktu(18),
                sekarang=waktu(21),
            )


class PembatalanSesiTests(unittest.TestCase):
    def setUp(self):
        self.sesi = (
            SesiPeminjaman(1, waktu(18), waktu(20)),
            SesiPeminjaman(2, waktu(20), waktu(22)),
        )

    def test_sesi_aktif_terakhir_tidak_bisa_dibatalkan(self):
        with self.assertRaises(SesiTerakhirAktifError):
            batalkan_sesi(
                peminjaman_sesi_id=1,
                sesi_peminjaman=(self.sesi[0],),
                alasan="No Class",
                peminjaman_aktif=True,
            )

    def test_sesi_batal_disimpan_dan_batas_dihitung_ulang(self):
        hasil = batalkan_sesi(
            peminjaman_sesi_id=2,
            sesi_peminjaman=self.sesi,
            alasan=" No Class ",
            peminjaman_aktif=True,
        )

        self.assertEqual(hasil[1].status, "dibatalkan")
        self.assertEqual(hasil[1].alasan_batal, "No Class")
        self.assertEqual(hitung_batas_belum_kembali(hasil), waktu(20))

    def test_hanya_sesi_aktif_pada_peminjaman_yang_bisa_dibatalkan(self):
        batal = SesiPeminjaman(1, waktu(18), waktu(20), status="dibatalkan")
        with self.assertRaises(StatusTidakSesuaiError):
            batalkan_sesi(
                peminjaman_sesi_id=1,
                sesi_peminjaman=(batal, self.sesi[1]),
                alasan="No Class",
                peminjaman_aktif=True,
            )

    def test_alasan_pembatalan_wajib(self):
        with self.assertRaises(ValidasiGagalError):
            batalkan_sesi(
                peminjaman_sesi_id=1,
                sesi_peminjaman=self.sesi,
                alasan="   ",
                peminjaman_aktif=True,
            )

    def test_sesi_pada_peminjaman_tutup_tidak_bisa_dibatalkan(self):
        with self.assertRaises(StatusTidakSesuaiError):
            batalkan_sesi(
                peminjaman_sesi_id=1,
                sesi_peminjaman=self.sesi,
                alasan="No Class",
                peminjaman_aktif=False,
            )


class KelengkapanTests(unittest.TestCase):
    def test_semua_item_diterima_berarti_lengkap(self):
        self.assertEqual(hitung_kelengkapan([1, 2], [1, 2]), "Lengkap")

    def test_item_yang_tidak_diterima_berarti_tidak_lengkap(self):
        self.assertEqual(hitung_kelengkapan([1, 2], [1]), "Tidak Lengkap")

    def test_inventaris_kosong_tidak_membuat_checklist_palsu(self):
        self.assertIsNone(hitung_kelengkapan([], []))
        self.assertFalse(perlu_catatan([], [], pengembali="Petugas"))
        self.assertTrue(
            perlu_catatan([], [], pengembali="", periksa_pengembali=True)
        )

    def test_catatan_wajib_jika_item_tidak_dicentang_atau_pengembali_kosong(self):
        self.assertTrue(perlu_catatan([1, 2], [1], pengembali="Petugas"))
        self.assertTrue(
            perlu_catatan([1], [1], pengembali=" ", periksa_pengembali=True)
        )
        self.assertFalse(perlu_catatan([1], [1], pengembali="Petugas"))
        self.assertFalse(perlu_catatan([1], [1]))


if __name__ == "__main__":
    unittest.main()
