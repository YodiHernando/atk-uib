"""Endpoint jadwal baca saja."""

from datetime import date, datetime
import sqlite3

from fastapi import APIRouter, Depends, Query

from backend.deps import PetugasLogin, get_database, get_petugas_login
from backend.errors import APIError
from config import WIB
from core.errors import AturanDomainError
from core.sesi import SesiJadwal, cari_sesi_bentrok
from db import repository
from .peminjaman import _parse_wib

router = APIRouter(tags=["Jadwal"])


@router.get("/jadwal")
def jadwal_harian(
    tanggal: date | None = Query(default=None),
    _petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    hari = tanggal or datetime.now(WIB).date()
    if hari == date.max:
        raise APIError("VALIDASI_GAGAL", "Tanggal tidak dapat diproses.", 422)
    rows = repository.jadwal_tanggal(connection, tanggal=hari)
    sesi = [
        SesiJadwal(int(row["id"]), str(row["jenis"]), str(row["judul"]),
                   str(row["pengampu"]), _parse_wib(str(row["mulai"])),
                   _parse_wib(str(row["selesai"])), row["kelas_peserta"])
        for row in rows
    ]
    sesi_per_ruangan: dict[str, list[SesiJadwal]] = {}
    for row, item in zip(rows, sesi):
        if not row["no_class"]:
            sesi_per_ruangan.setdefault(str(row["kode_cari"]), []).append(item)
    bentrok = set().union(*(cari_sesi_bentrok(group) for group in sesi_per_ruangan.values())) if sesi_per_ruangan else set()
    return {
        "tanggal": hari.isoformat(),
        "jadwal": [
            {**row, "bentrok": int(row["id"]) in bentrok}
            for row in rows
        ],
        "jumlah": len(rows),
    }


@router.post("/jadwal/{jadwal_id}/no-class")
def tandai_no_class(
    jadwal_id: int,
    petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    try:
        repository.tandai_jadwal_no_class(
            connection, jadwal_id=jadwal_id, tanggal=datetime.now(WIB).date(),
            petugas_id=petugas.id,
            waktu=datetime.now(WIB).replace(microsecond=0).isoformat(timespec="seconds"),
        )
    except AturanDomainError as exc:
        raise APIError(exc.kode_error, str(exc), 404 if exc.kode_error == "PEMINJAMAN_TIDAK_DITEMUKAN" else 409) from exc
    return {"jadwal_id": jadwal_id, "no_class": True, "pesan": "Jadwal ditandai No Class."}
