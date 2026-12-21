"""API administrasi data Tahap 2."""

from datetime import datetime
import sqlite3

from fastapi import APIRouter, Depends

from backend.deps import PetugasLogin, get_database, get_petugas_login
from backend.errors import APIError
from backend.schemas import ImporCSVRequest, InventarisRequest, RuanganRequest
from config import WIB
from core.errors import AturanDomainError
from core.kode_ruangan import normalisasi_kode_ruangan
from db import repository

router = APIRouter(prefix="/pengelolaan", tags=["Pengelolaan Tahap 2"])


@router.get("/ruangan")
def daftar_ruangan(
    _petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    rows = repository.daftar_ruangan_pengelolaan(connection)
    return {"ruangan": rows, "jumlah": len(rows)}


@router.post("/ruangan", status_code=201)
def tambah_ruangan(
    data: RuanganRequest,
    petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    _simpan_ruangan(connection, data, petugas, kode_lama=None)
    return {"kode_ruangan": data.kode_ruangan.strip(), "pesan": "Ruangan berhasil ditambahkan."}


@router.put("/ruangan/{kode}")
def ubah_ruangan(
    kode: str, data: RuanganRequest,
    petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    _simpan_ruangan(connection, data, petugas, kode_lama=normalisasi_kode_ruangan(kode))
    return {"kode_ruangan": data.kode_ruangan.strip(), "pesan": "Data ruangan berhasil diperbarui."}


@router.delete("/ruangan/{kode}")
def arsip_ruangan(
    kode: str,
    petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    try:
        repository.arsipkan_ruangan(connection, kode_cari=normalisasi_kode_ruangan(kode),
                                    petugas_id=petugas.id, waktu=_sekarang())
    except AturanDomainError as exc:
        raise _error_domain(exc) from exc
    return {"pesan": "Ruangan diarsipkan."}


@router.get("/ruangan/{kode}/inventaris")
def daftar_inventaris(
    kode: str,
    _petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    rows = repository.daftar_inventaris_ruangan(connection, kode_cari=normalisasi_kode_ruangan(kode))
    if rows is None:
        raise APIError("RUANGAN_TIDAK_DITEMUKAN", "Ruangan tidak ditemukan.", 404)
    return {"inventaris": rows, "jumlah": len(rows)}


@router.post("/ruangan/{kode}/inventaris", status_code=201)
def tambah_inventaris(
    kode: str, data: InventarisRequest,
    petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    return _simpan_inventaris(connection, kode, data, petugas)


@router.put("/ruangan/{kode}/inventaris/{item_id}")
def ubah_inventaris(
    kode: str, item_id: int, data: InventarisRequest,
    petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    return _simpan_inventaris(connection, kode, data, petugas, item_id=item_id)


@router.delete("/ruangan/{kode}/inventaris/{item_id}")
def arsip_inventaris(
    kode: str, item_id: int,
    petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    try:
        repository.arsipkan_item_inventaris(
            connection, kode_cari=normalisasi_kode_ruangan(kode), item_id=item_id,
            petugas_id=petugas.id, waktu=_sekarang(),
        )
    except AturanDomainError as exc:
        raise _error_domain(exc) from exc
    return {"pesan": "Item inventaris diarsipkan. Riwayat peminjaman tetap tersimpan."}


@router.post("/csv/{jenis}")
def impor_csv(
    jenis: str, data: ImporCSVRequest,
    petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    jenis_didukung = {"ruangan", "inventaris", "jadwal_kuliah", "kegiatan"}
    if jenis not in jenis_didukung:
        raise APIError("VALIDASI_GAGAL", "Pilih jenis CSV yang didukung.", 422)
    expected = {
        "ruangan": "ruangan.csv", "inventaris": "item_inventaris.csv",
        "jadwal_kuliah": "jadwal_kuliah.csv", "kegiatan": "kegiatan.csv",
    }[jenis]
    if data.nama_file.lower() != expected:
        raise APIError("VALIDASI_GAGAL", f"Pilih file {expected} untuk jenis data ini.", 422)
    try:
        count = repository.impor_csv_pengelolaan(
            connection, jenis=jenis, isi=data.isi,
            petugas_id=petugas.id, waktu=_sekarang(),
        )
    except AturanDomainError as exc:
        raise _error_domain(exc) from exc
    except (ValueError, sqlite3.IntegrityError) as exc:
        raise APIError("VALIDASI_GAGAL", "Isi CSV memiliki nilai duplikat atau format yang tidak valid.", 422) from exc
    return {"jenis": jenis, "jumlah_baris": count, "pesan": f"{count} baris berhasil diperbarui."}


def _simpan_ruangan(connection, data, petugas, *, kode_lama):
    kode_asli = data.kode_ruangan.strip()
    kode_baru = normalisasi_kode_ruangan(kode_asli)
    if not kode_baru:
        raise APIError("VALIDASI_GAGAL", "Kode ruangan wajib diisi.", 422)
    try:
        repository.simpan_ruangan(
            connection, kode_cari=kode_baru, kode_ruangan=kode_asli,
            nama=data.nama.strip(), gedung=data.gedung.strip(), jenis=data.jenis.strip(),
            kapasitas=data.kapasitas, jenis_ac=data.jenis_ac.strip() if data.jenis_ac else None,
            perangkat_tayang=data.perangkat_tayang.strip() if data.perangkat_tayang else None,
            petugas_id=petugas.id, waktu=_sekarang(), kode_lama=kode_lama,
        )
    except AturanDomainError as exc:
        raise _error_domain(exc) from exc
    except sqlite3.IntegrityError as exc:
        raise APIError("DATA_SUDAH_ADA", "Kode ruangan tersebut sudah digunakan.", 409) from exc


def _simpan_inventaris(connection, kode, data, petugas, *, item_id=None):
    try:
        saved_id = repository.simpan_item_inventaris(
            connection, kode_cari=normalisasi_kode_ruangan(kode), nama=data.nama.strip(),
            jumlah=data.jumlah, petugas_id=petugas.id, waktu=_sekarang(), item_id=item_id,
        )
    except AturanDomainError as exc:
        raise _error_domain(exc) from exc
    except sqlite3.IntegrityError as exc:
        raise APIError("DATA_SUDAH_ADA", "Nama item tersebut sudah ada di ruangan ini.", 409) from exc
    return {"item_id": saved_id, "pesan": "Inventaris berhasil disimpan."}


def _sekarang():
    return datetime.now(WIB).replace(microsecond=0).isoformat(timespec="seconds")


def _error_domain(error: AturanDomainError) -> APIError:
    kode = error.kode_error
    status = 404 if kode in {"RUANGAN_TIDAK_DITEMUKAN", "PEMINJAMAN_TIDAK_DITEMUKAN"} else 422 if kode == "VALIDASI_GAGAL" else 409
    return APIError(kode, str(error), status)
