"""Endpoint ambil ATK."""

from datetime import date, datetime, timedelta
import sqlite3

from fastapi import APIRouter, Depends

from backend.deps import PetugasLogin, get_database, get_petugas_login
from backend.errors import APIError
from backend.schemas import (
    AmbilRequest, BatalkanSesiRequest, HapusPeminjamanRequest, HilangRequest,
    KoreksiRequest, KembaliRequest, SerahTerimaRequest,
    TambahSesiRequest, UbahPeminjamanRequest,
)
from config import TOLERANSI_AMBIL_AWAL_MENIT, WIB
from core.errors import AturanDomainError
from core.riwayat import buat_penanda_riwayat
from core.sesi import SesiJadwal, buat_sesi_manual, tentukan_sesi
from core.status import SesiPeminjaman, hitung_batas_belum_kembali, hitung_status_atk
from core.waktu import pastikan_waktu_wib
from core.kode_ruangan import normalisasi_kode_ruangan
from db import repository
from db.repository import SesiPeminjamanInput


router = APIRouter(tags=["Peminjaman"])


@router.post("/ambil", status_code=201)
def ambil_atk(
    data: AmbilRequest,
    petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    kode_cari = normalisasi_kode_ruangan(data.kode_ruangan)
    sekarang = datetime.now(WIB).replace(microsecond=0)
    ruangan = repository.cari_data_ruangan(
        connection,
        kode_cari=kode_cari,
        tanggal=sekarang.date(),
    )
    if ruangan is None:
        raise APIError(
            "RUANGAN_TIDAK_DITEMUKAN",
            "Kode ruangan tidak ditemukan. Periksa penulisan kode.",
            404,
        )
    if len(set(data.item_dibawa)) != len(data.item_dibawa):
        raise APIError("VALIDASI_GAGAL", "Item checklist tidak boleh berulang.", 422)
    if len(set(data.jadwal_ids)) != len(data.jadwal_ids):
        raise APIError("VALIDASI_GAGAL", "Sesi tidak boleh dipilih berulang.", 422)

    sesi_kuliah: list[SesiJadwal] = []
    kegiatan: list[SesiJadwal] = []
    jadwal_by_id: dict[int, SesiJadwal] = {}
    for row in ruangan["jadwal_hari_ini"]:
        sesi = SesiJadwal(
            jadwal_id=int(row["id"]),
            jenis=str(row["jenis"]),
            judul=str(row["judul"]),
            pengampu=str(row["pengampu"]),
            kelas_peserta=row["kelas_peserta"],
            mulai=_parse_wib(str(row["mulai"])),
            selesai=_parse_wib(str(row["selesai"])),
        )
        jadwal_by_id[sesi.jadwal_id] = sesi
        (sesi_kuliah if sesi.jenis == "kuliah" else kegiatan).append(sesi)

    hasil = tentukan_sesi(
        sekarang=sekarang,
        sesi_kuliah=sesi_kuliah,
        kegiatan=kegiatan,
    )
    sesi_simpan = _sesi_yang_dipilih(
        data=data,
        sekarang=sekarang,
        jadwal_by_id=jadwal_by_id,
        hasil=hasil,
    )
    diambil_pada = sekarang.isoformat(timespec="seconds")
    try:
        peminjaman_id = repository.ambil_atk(
            connection,
            kode_cari=kode_cari,
            peminjam=data.peminjam.strip(),
            catatan=data.catatan.strip(),
            diambil_pada=diambil_pada,
            petugas_id=petugas.id,
            item_dibawa_ids=data.item_dibawa,
            sesi=sesi_simpan,
        )
    except AturanDomainError as exc:
        raise _error_domain(exc) from exc
    except sqlite3.IntegrityError as exc:
        if "peminjaman.kode_cari" in str(exc):
            raise APIError(
                "RUANGAN_SEDANG_DIPINJAM",
                "Ruangan sedang dipinjam. Muat ulang status ruangan.",
                409,
            ) from exc
        raise APIError("INTERNAL_ERROR", "Data peminjaman tidak dapat disimpan.", 500) from exc

    return {
        "peminjaman_id": peminjaman_id,
        "kode_ruangan": ruangan["ruangan"]["kode_ruangan"],
        "peminjam": data.peminjam.strip(),
        "sesi": [
            {
                "jadwal_id": sesi.jadwal_id,
                "penanda": sesi.penanda,
                "judul": sesi.keterangan
                if sesi.jadwal_id is None
                else jadwal_by_id[sesi.jadwal_id].judul,
            }
            for sesi in sesi_simpan
        ],
    }


@router.get("/peminjaman/aktif")
def daftar_peminjaman_aktif(
    _petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    sekarang = datetime.now(WIB)
    daftar = []
    for pinjam in repository.daftar_peminjaman_aktif(connection):
        sesi = [
            SesiPeminjaman(
                peminjaman_sesi_id=int(item["id"]),
                mulai=_parse_wib(str(item["mulai"])),
                selesai=_parse_wib(str(item["selesai"])),
                status=str(item["status"]),
            )
            for item in pinjam["sesi"]
        ]
        batas = hitung_batas_belum_kembali(sesi)
        pinjam["batas_belum_kembali"] = batas.isoformat(timespec="seconds")
        pinjam["status"] = hitung_status_atk(
            ada_peminjaman_aktif=True,
            ada_titipan_belum_diterima=False,
            sekarang=sekarang,
            batas_belum_kembali=batas,
        ).value
        daftar.append(pinjam)
    daftar.sort(key=lambda item: (
        item["status"] != "Belum Kembali", item["batas_belum_kembali"],
        item["diambil_pada"], item["id"],
    ))
    return {"peminjaman": daftar, "jumlah": len(daftar)}


def _sesi_yang_dipilih(
    *,
    data: AmbilRequest,
    sekarang: datetime,
    jadwal_by_id: dict[int, SesiJadwal],
    hasil,
) -> list[SesiPeminjamanInput]:
    if data.sesi_manual is not None:
        if data.jadwal_ids:
            raise APIError(
                "VALIDASI_GAGAL",
                "Pilih sesi jadwal atau sesi manual, jangan keduanya sekaligus.",
                422,
            )
        try:
            manual = buat_sesi_manual(
                sekarang=sekarang,
                mulai=data.sesi_manual.mulai,
                selesai=data.sesi_manual.selesai,
                keterangan=data.sesi_manual.keterangan,
            )
        except AturanDomainError as exc:
            raise _error_domain(exc) from exc
        return [
            SesiPeminjamanInput(
                jadwal_id=None,
                penanda=manual.penanda,
                mulai=manual.mulai.isoformat(timespec="seconds"),
                selesai=manual.selesai.isoformat(timespec="seconds"),
                keterangan=manual.keterangan,
            )
        ]

    if not data.jadwal_ids:
        if hasil.perlu_pilih_sesi:
            raise APIError(
                "PERLU_PILIH_SESI",
                "Pilih sesi yang benar sebelum menyimpan peminjaman.",
                409,
            )
        if hasil.sesi_terpilih:
            ids = [item.sesi.jadwal_id for item in hasil.sesi_terpilih]
        else:
            raise APIError(
                "VALIDASI_GAGAL",
                "Pilih sesi jadwal atau isi sesi manual.",
                422,
            )
    else:
        ids = data.jadwal_ids

    sesi_tidak_ditemukan = [jadwal_id for jadwal_id in ids if jadwal_id not in jadwal_by_id]
    if sesi_tidak_ditemukan:
        raise APIError(
            "VALIDASI_GAGAL",
            "Sesi yang dipilih tidak tersedia untuk ruangan dan tanggal ini.",
            422,
        )
    penanda_otomatis = {
        item.sesi.jadwal_id: item.penanda for item in hasil.sesi_terpilih
    }
    hasil_simpan: list[SesiPeminjamanInput] = []
    for jadwal_id in ids:
        sesi = jadwal_by_id[jadwal_id]
        penanda = penanda_otomatis.get(jadwal_id)
        if penanda is None:
            if sesi.mulai <= sekarang < sesi.selesai:
                penanda = "pasti"
            elif (
                timedelta(0) <= sesi.mulai - sekarang
                <= timedelta(minutes=TOLERANSI_AMBIL_AWAL_MENIT)
            ):
                penanda = "ambil_lebih_awal"
        if penanda is None:
            penanda = "tambahan"
        hasil_simpan.append(
            SesiPeminjamanInput(jadwal_id=jadwal_id, penanda=penanda)
        )
    return hasil_simpan


def _parse_wib(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value)
        pastikan_waktu_wib(parsed)
        return parsed.astimezone(WIB)
    except (TypeError, ValueError) as exc:
        raise APIError("INTERNAL_ERROR", "Data waktu pada jadwal tidak valid.", 500) from exc


def _error_domain(error: AturanDomainError) -> APIError:
    status_by_code = {
        "VALIDASI_GAGAL": 422,
        "WAKTU_TIDAK_VALID": 422,
        "AKUN_SUDAH_ADA": 409,
        "RUANGAN_TIDAK_DITEMUKAN": 404,
        "PEMINJAMAN_TIDAK_DITEMUKAN": 404,
        "RUANGAN_SEDANG_DIPINJAM": 409,
        "RUANGAN_DITITIP_SECURITY": 409,
        "TIDAK_ADA_PEMINJAMAN_AKTIF": 409,
        "PERLU_PILIH_SESI": 409,
        "SESI_BENTROK": 409,
        "SESI_TERAKHIR_AKTIF": 409,
        "STATUS_TIDAK_SESUAI": 409,
    }
    return APIError(
        error.kode_error,
        str(error),
        status_by_code.get(error.kode_error, 422),
    )


@router.get("/peminjaman/{peminjaman_id}")
def detail_peminjaman(
    peminjaman_id: int,
    _petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    data = repository.detail_peminjaman(connection, peminjaman_id=peminjaman_id)
    if data is None:
        raise APIError("PEMINJAMAN_TIDAK_DITEMUKAN", "Peminjaman tidak ditemukan.", 404)
    sesi_aktif = [item for item in data["sesi"] if item["status"] == "aktif"]
    batas = None
    status = "Ditutup"
    if data["aktif"]:
        domain = [SesiPeminjaman(int(item["id"]), _parse_wib(str(item["mulai"])),
                                 _parse_wib(str(item["selesai"])), str(item["status"]))
                  for item in sesi_aktif]
        batas_dt = hitung_batas_belum_kembali(domain)
        batas = batas_dt.isoformat(timespec="seconds")
        status = hitung_status_atk(
            ada_peminjaman_aktif=True, ada_titipan_belum_diterima=False,
            sekarang=datetime.now(WIB), batas_belum_kembali=batas_dt,
        ).value
    data["batas_belum_kembali"] = batas
    data["status"] = status
    return data


@router.put("/peminjaman/{peminjaman_id}")
def ubah_data_peminjaman(
    peminjaman_id: int, data: UbahPeminjamanRequest,
    petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    try:
        repository.ubah_peminjaman(
            connection, peminjaman_id=peminjaman_id,
            peminjam=data.peminjam, catatan_ambil=data.catatan_ambil,
            alasan=data.alasan, petugas_id=petugas.id,
            waktu=datetime.now(WIB).replace(microsecond=0).isoformat(timespec="seconds"),
        )
    except AturanDomainError as exc:
        raise _error_domain(exc) from exc
    return {"peminjaman_id": peminjaman_id, "pesan": "Data peminjaman diperbarui dan dicatat di audit."}


@router.delete("/peminjaman/{peminjaman_id}")
def hapus_permanen_peminjaman(
    peminjaman_id: int, data: HapusPeminjamanRequest,
    petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    try:
        repository.hapus_permanen_peminjaman(
            connection, peminjaman_id=peminjaman_id, alasan=data.alasan,
            waktu=datetime.now(WIB).replace(microsecond=0).isoformat(timespec="seconds"),
            petugas_id=petugas.id,
        )
    except AturanDomainError as exc:
        raise _error_domain(exc) from exc
    return {"peminjaman_id": peminjaman_id, "pesan": "Peminjaman dihapus permanen; log audit dipertahankan."}


@router.get("/riwayat")
def riwayat_peminjaman(
    kode: str,
    _petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    kode_cari = normalisasi_kode_ruangan(kode)
    if not kode_cari:
        raise APIError("VALIDASI_GAGAL", "Kode ruangan wajib diisi.", 422)
    ruangan = repository.cari_data_ruangan(
        connection, kode_cari=kode_cari, tanggal=datetime.now(WIB).date()
    )
    if ruangan is None:
        raise APIError("RUANGAN_TIDAK_DITEMUKAN", "Kode ruangan tidak ditemukan.", 404)
    daftar = repository.riwayat_ruangan(connection, kode_cari=kode_cari) or []
    for pinjam in daftar:
        pinjam["penanda"] = buat_penanda_riwayat(
            cara_tutup=pinjam["cara_tutup"], kelengkapan=pinjam["kelengkapan"],
            sesi=pinjam["sesi"], input_susulan=bool(pinjam["input_susulan"]),
            dihapus=pinjam["dihapus_pada"] is not None,
        )
    return {
        "kode_ruangan": ruangan["ruangan"]["kode_ruangan"],
        "nama_ruangan": ruangan["ruangan"]["nama"],
        "peminjam_terakhir": next((item["peminjam"] for item in daftar if item["dihapus_pada"] is None), None),
        "peminjaman": daftar,
        "jumlah": len(daftar),
    }


@router.post("/peminjaman/{peminjaman_id}/kembali")
def kembali_peminjaman(
    peminjaman_id: int, data: KembaliRequest,
    petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    _unik(data.item_diterima, "Item checklist tidak boleh berulang.")
    sekarang = datetime.now(WIB).replace(microsecond=0).isoformat(timespec="seconds")
    try:
        kelengkapan = repository.tutup_peminjaman(
            connection, peminjaman_id=peminjaman_id, item_diterima_ids=data.item_diterima,
            pengembali=data.pengembali, kondisi=data.kondisi, cara=data.cara,
            catatan=data.catatan, waktu_kembali=sekarang, dicatat_pada=sekarang,
            petugas_id=petugas.id,
        )
    except AturanDomainError as exc:
        raise _error_domain(exc) from exc
    return {"peminjaman_id": peminjaman_id, "kelengkapan": kelengkapan,
            "cara": data.cara, "menunggu_penerimaan_baak": data.cara == "titip_security"}


@router.post("/peminjaman/{peminjaman_id}/serah-terima", status_code=201)
def serah_terima_peminjaman(
    peminjaman_id: int, data: SerahTerimaRequest,
    petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    _unik(data.item_dibawa, "Item checklist tidak boleh berulang.")
    _unik(data.jadwal_ids, "Sesi tidak boleh dipilih berulang.")
    sekarang = datetime.now(WIB).replace(microsecond=0)
    try:
        lama = repository.detail_peminjaman(connection, peminjaman_id=peminjaman_id)
        if lama is None:
            raise APIError("PEMINJAMAN_TIDAK_DITEMUKAN", "Peminjaman tidak ditemukan.", 404)
        if not lama["aktif"]:
            raise APIError("TIDAK_ADA_PEMINJAMAN_AKTIF", "Peminjaman sudah ditutup.", 409)
        ruangan = repository.cari_data_ruangan(connection, kode_cari=str(lama["kode_cari"]), tanggal=sekarang.date())
        sesi = _sesi_yang_dipilih(data=data, sekarang=sekarang,
                                  jadwal_by_id=_jadwal_by_id(ruangan["jadwal_hari_ini"]),
                                  hasil=_tentukan(ruangan["jadwal_hari_ini"], sekarang))
        lama_id, baru_id = repository.serah_terima(
            connection, peminjaman_id=peminjaman_id, peminjam_baru=data.peminjam_baru.strip(),
            diambil_pada=sekarang.isoformat(timespec="seconds"), petugas_id=petugas.id,
            item_dibawa_ids=data.item_dibawa, sesi_baru=sesi,
            kondisi=data.kondisi.strip(), catatan=data.catatan.strip(),
        )
    except AturanDomainError as exc:
        raise _error_domain(exc) from exc
    return {"peminjaman_lama_id": lama_id, "peminjaman_baru_id": baru_id,
            "peminjam_baru": data.peminjam_baru.strip(),
            "sesi": [{"jadwal_id": item.jadwal_id, "penanda": item.penanda} for item in sesi]}


@router.post("/peminjaman/{peminjaman_id}/koreksi")
def koreksi_peminjaman(
    peminjaman_id: int, data: KoreksiRequest,
    petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    _unik(data.item_diterima, "Item checklist tidak boleh berulang.")
    sekarang_dt = datetime.now(WIB).replace(microsecond=0)
    try:
        pastikan_waktu_wib(data.waktu_kembali)
    except ValueError as exc:
        raise APIError("WAKTU_TIDAK_VALID", str(exc), 422) from exc
    waktu = data.waktu_kembali.astimezone(WIB)
    pinjam = repository.detail_peminjaman(connection, peminjaman_id=peminjaman_id)
    if pinjam is None:
        raise APIError("PEMINJAMAN_TIDAK_DITEMUKAN", "Peminjaman tidak ditemukan.", 404)
    if waktu < _parse_wib(str(pinjam["diambil_pada"])) or waktu > sekarang_dt:
        raise APIError("WAKTU_TIDAK_VALID", "Waktu kembali tidak boleh sebelum waktu ambil atau di masa depan.", 422)
    try:
        kelengkapan = repository.koreksi_peminjaman(
            connection, peminjaman_id=peminjaman_id, item_diterima_ids=data.item_diterima,
            pengembali=data.pengembali, kondisi=data.kondisi, alasan=data.alasan,
            waktu_kembali=waktu.isoformat(timespec="seconds"),
            dicatat_pada=sekarang_dt.isoformat(timespec="seconds"), petugas_id=petugas.id,
        )
    except AturanDomainError as exc:
        raise _error_domain(exc) from exc
    return {"peminjaman_id": peminjaman_id, "kelengkapan": kelengkapan,
            "waktu_kembali": waktu.isoformat(timespec="seconds"), "penanda": "Dikoreksi"}


@router.post("/peminjaman/{peminjaman_id}/hilang")
def hilang_peminjaman(
    peminjaman_id: int, data: HilangRequest,
    petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    _unik(data.item_diterima, "Item checklist tidak boleh berulang.")
    sekarang = datetime.now(WIB).replace(microsecond=0).isoformat(timespec="seconds")
    try:
        repository.tutup_hilang(connection, peminjaman_id=peminjaman_id,
                                item_diterima_ids=data.item_diterima, alasan=data.alasan,
                                waktu=sekarang, petugas_id=petugas.id)
    except AturanDomainError as exc:
        raise _error_domain(exc) from exc
    return {"peminjaman_id": peminjaman_id, "kelengkapan": "Tidak Lengkap",
            "status_ruangan": "Tersedia", "penanda": "Hilang"}


@router.post("/peminjaman/{peminjaman_id}/tambah-sesi", status_code=201)
def tambah_sesi_peminjaman(
    peminjaman_id: int, data: TambahSesiRequest,
    petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    if (data.jadwal_id is None) == (data.sesi_manual is None):
        raise APIError("VALIDASI_GAGAL", "Pilih satu sesi jadwal atau isi sesi manual.", 422)
    sekarang = datetime.now(WIB).replace(microsecond=0)
    if data.sesi_manual:
        try:
            manual = buat_sesi_manual(sekarang=sekarang, mulai=data.sesi_manual.mulai,
                                      selesai=data.sesi_manual.selesai,
                                      keterangan=data.sesi_manual.keterangan)
        except AturanDomainError as exc:
            raise _error_domain(exc) from exc
        sesi = SesiPeminjamanInput(None, manual.penanda,
                                   manual.mulai.isoformat(timespec="seconds"),
                                   manual.selesai.isoformat(timespec="seconds"), manual.keterangan)
    else:
        sesi = SesiPeminjamanInput(data.jadwal_id, "tambahan")
    try:
        sesi_id, batas = repository.tambah_sesi(
            connection, peminjaman_id=peminjaman_id, sesi=sesi,
            waktu=sekarang.isoformat(timespec="seconds"), petugas_id=petugas.id,
        )
    except AturanDomainError as exc:
        raise _error_domain(exc) from exc
    return {"peminjaman_sesi_id": sesi_id, "batas_belum_kembali": batas}


@router.post("/peminjaman/{peminjaman_id}/batalkan-sesi")
def batalkan_sesi_peminjaman(
    peminjaman_id: int, data: BatalkanSesiRequest,
    petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    sekarang = datetime.now(WIB).replace(microsecond=0).isoformat(timespec="seconds")
    try:
        batas = repository.batalkan_sesi(
            connection, peminjaman_id=peminjaman_id,
            peminjaman_sesi_id=data.peminjaman_sesi_id, alasan=data.alasan,
            dibatalkan_pada=sekarang, petugas_id=petugas.id,
        )
    except AturanDomainError as exc:
        raise _error_domain(exc) from exc
    return {"peminjaman_id": peminjaman_id, "batas_belum_kembali": batas}


def _unik(values: list[int], message: str) -> None:
    if len(set(values)) != len(values):
        raise APIError("VALIDASI_GAGAL", message, 422)


def _jadwal_by_id(rows) -> dict[int, SesiJadwal]:
    hasil = {}
    for row in rows:
        sesi = SesiJadwal(int(row["id"]), str(row["jenis"]), str(row["judul"]),
                          str(row["pengampu"]), _parse_wib(str(row["mulai"])),
                          _parse_wib(str(row["selesai"])), row["kelas_peserta"])
        hasil[sesi.jadwal_id] = sesi
    return hasil


def _tentukan(rows, sekarang):
    by_id = _jadwal_by_id(rows)
    kuliah = [item for item in by_id.values() if item.jenis == "kuliah"]
    kegiatan = [item for item in by_id.values() if item.jenis != "kuliah"]
    return tentukan_sesi(sekarang=sekarang, sesi_kuliah=kuliah, kegiatan=kegiatan)
