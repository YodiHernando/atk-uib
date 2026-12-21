"""Endpoint daftar dan penerimaan paket titipan security."""

from datetime import datetime
import sqlite3

from fastapi import APIRouter, Depends

from backend.deps import PetugasLogin, get_database, get_petugas_login
from backend.errors import APIError
from backend.schemas import TerimaTitipanRequest
from config import WIB
from core.errors import AturanDomainError
from db import repository


router = APIRouter(prefix="/titipan", tags=["Titipan security"])


@router.get("")
def daftar_titipan(
    _petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    daftar = repository.daftar_titipan_belum_diterima(connection)
    return {"titipan": daftar, "jumlah": len(daftar)}


@router.post("/{peminjaman_id}/diterima-baak")
def terima_titipan(
    peminjaman_id: int,
    data: TerimaTitipanRequest,
    petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    if not data.sudah_diperiksa:
        raise APIError(
            "VALIDASI_GAGAL",
            "Konfirmasi bahwa paket sudah diperiksa sebelum menerima titipan.",
            422,
        )
    waktu = datetime.now(WIB).replace(microsecond=0).isoformat(timespec="seconds")
    try:
        repository.terima_titipan_baak(
            connection, peminjaman_id=peminjaman_id, waktu=waktu, petugas_id=petugas.id
        )
    except AturanDomainError as exc:
        raise APIError(exc.kode_error, str(exc), 404 if exc.kode_error == "PEMINJAMAN_TIDAK_DITEMUKAN" else 409) from exc
    return {"peminjaman_id": peminjaman_id, "diterima_baak_pada": waktu,
            "status_ruangan": "Tersedia"}
