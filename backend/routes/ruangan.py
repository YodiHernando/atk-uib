"""Endpoint baca status ruangan, inventaris, dan jadwal hari ini."""

from datetime import datetime, time
import sqlite3

from fastapi import APIRouter, Depends, Query

from backend.deps import PetugasLogin, get_database, get_petugas_login
from backend.errors import APIError
from config import JAM_TUTUP_BAAK, WIB
from core.errors import ValidasiGagalError
from core.kode_ruangan import normalisasi_kode_ruangan
from core.sesi import SesiJadwal, tentukan_sesi
from core.status import SesiPeminjaman, hitung_batas_belum_kembali, hitung_status_atk
from core.waktu import pastikan_waktu_wib
from db import repository


router = APIRouter(prefix="/ruangan", tags=["Ruangan"])


@router.get("/cari")
def cari_ruangan(
    kode: str = Query(min_length=1, max_length=40),
    _petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    kode_cari = normalisasi_kode_ruangan(kode)
    if not kode_cari:
        raise APIError("VALIDASI_GAGAL", "Kode ruangan wajib diisi.", 422)
    sekarang = datetime.now(WIB)
    data = repository.cari_data_ruangan(
        connection,
        kode_cari=kode_cari,
        tanggal=sekarang.date(),
    )
    if data is None:
        raise APIError(
            "RUANGAN_TIDAK_DITEMUKAN",
            "Kode ruangan tidak ditemukan. Periksa penulisan kode.",
            404,
        )

    jadwal_hari_ini = data["jadwal_hari_ini"]
    sesi_kuliah: list[SesiJadwal] = []
    kegiatan: list[SesiJadwal] = []
    sesi_by_id: dict[int, SesiJadwal] = {}
    for row in jadwal_hari_ini:
        sesi = SesiJadwal(
            jadwal_id=int(row["id"]),
            jenis=str(row["jenis"]),
            judul=str(row["judul"]),
            pengampu=str(row["pengampu"]),
            kelas_peserta=row["kelas_peserta"],
            mulai=_parse_wib(str(row["mulai"])),
            selesai=_parse_wib(str(row["selesai"])),
        )
        sesi_by_id[sesi.jadwal_id] = sesi
        (sesi_kuliah if sesi.jenis == "kuliah" else kegiatan).append(sesi)

    penentuan = tentukan_sesi(
        sekarang=sekarang,
        sesi_kuliah=sesi_kuliah,
        kegiatan=kegiatan,
    )
    kandidat_sesi = [
        {"jadwal_id": hasil.sesi.jadwal_id, "penanda": hasil.penanda}
        for hasil in penentuan.sesi_terpilih
    ]

    peminjaman = data["peminjaman_aktif"]
    ada_peminjaman_aktif = peminjaman is not None
    batas = None
    if ada_peminjaman_aktif:
        sesi_aktif = [
            SesiPeminjaman(
                peminjaman_sesi_id=int(row["id"]),
                mulai=_parse_wib(str(row["mulai"])),
                selesai=_parse_wib(str(row["selesai"])),
                status=str(row["status"]),
            )
            for row in peminjaman["sesi"]
        ]
        try:
            batas = hitung_batas_belum_kembali(sesi_aktif)
        except (ValidasiGagalError, ValueError) as exc:
            raise APIError("INTERNAL_ERROR", "Data sesi peminjaman tidak valid.", 500) from exc
        peminjaman["batas_belum_kembali"] = batas.isoformat(timespec="seconds")

    try:
        status = hitung_status_atk(
            ada_peminjaman_aktif=ada_peminjaman_aktif,
            ada_titipan_belum_diterima=bool(data["ada_titipan_belum_diterima"]),
            sekarang=sekarang,
            batas_belum_kembali=batas,
        )
    except (ValidasiGagalError, ValueError) as exc:
        raise APIError("INTERNAL_ERROR", "Status ruangan tidak dapat dihitung.", 500) from exc

    ruangan = data["ruangan"]
    return {
        "kode_ruangan": ruangan["kode_ruangan"],
        "nama": ruangan["nama"],
        "gedung": ruangan["gedung"],
        "jenis": ruangan["jenis"],
        "kapasitas": ruangan["kapasitas"],
        "jenis_ac": ruangan["jenis_ac"],
        "perangkat_tayang": ruangan["perangkat_tayang"],
        "status": status.value,
        "waktu_sekarang": sekarang.isoformat(timespec="seconds"),
        "sesi_manual_default": {
            "mulai": sekarang.isoformat(timespec="seconds"),
            "selesai": datetime.combine(
                sekarang.date(), time.fromisoformat(JAM_TUTUP_BAAK), tzinfo=WIB
            ).isoformat(timespec="seconds"),
        },
        "cara_kembali_default": "titip_security" if sekarang.time() >= time.fromisoformat(JAM_TUTUP_BAAK) else "kembali",
        "inventaris": data["inventaris"],
        "jadwal_hari_ini": [dict(row) for row in jadwal_hari_ini],
        "kandidat_sesi": kandidat_sesi,
        "perlu_pilih_sesi": penentuan.perlu_pilih_sesi,
        "peminjaman_aktif": peminjaman,
    }


def _parse_wib(value: str) -> datetime:
    try:
        result = datetime.fromisoformat(value)
        pastikan_waktu_wib(result)
        return result.astimezone(WIB)
    except (TypeError, ValueError) as exc:
        raise APIError("INTERNAL_ERROR", "Data waktu pada jadwal tidak valid.", 500) from exc
