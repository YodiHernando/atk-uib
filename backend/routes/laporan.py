"""Endpoint ekspor laporan transaksi ke CSV."""

from datetime import date
import csv
from io import StringIO
import sqlite3

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from backend.deps import PetugasLogin, get_database, get_petugas_login
from backend.errors import APIError
from core.riwayat import buat_penanda_riwayat
from db import repository

router = APIRouter(tags=["Laporan"])
KOLOM = ["tanggal_ambil", "kode_ruangan", "peminjam", "sesi", "petugas_ambil",
         "diambil_pada", "pengembali", "waktu_kembali", "cara_tutup", "kelengkapan",
         "penanda", "petugas_tutup", "diterima_baak_pada", "catatan_tutup"]


@router.get("/laporan.csv")
def unduh_laporan(
    mulai: date = Query(...),
    sampai: date = Query(...),
    _petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    if sampai < mulai or sampai == date.max:
        raise APIError("VALIDASI_GAGAL", "Rentang tanggal laporan tidak valid.", 422)
    rows = repository.laporan_peminjaman(connection, mulai=mulai, sampai=sampai)
    output = StringIO(newline="")
    writer = csv.writer(output, delimiter=",")
    writer.writerow(KOLOM)
    for row in rows:
        penanda = buat_penanda_riwayat(cara_tutup=row["cara_tutup"],
                                       kelengkapan=row["kelengkapan"], sesi=row["sesi"],
                                       input_susulan=bool(row["input_susulan"]),
                                       dihapus=row["dihapus_pada"] is not None)
        writer.writerow([
            str(row["diambil_pada"])[:10], row["kode_ruangan"], row["peminjam"],
            ";".join(f'{item["judul"]} ({item["mulai"]}–{item["selesai"]})'
                     for item in row["sesi"]), row["petugas_ambil"], row["diambil_pada"],
            row["pengembali"] or "", row["waktu_kembali"] or "", row["cara_tutup"] or "",
            row["kelengkapan"] or "", ";".join(penanda), row["petugas_tutup"] or "",
            row["diterima_baak_pada"] or "", row["catatan_tutup"] or "",
        ])
    filename = f"laporan-atk-{mulai.isoformat()}-{sampai.isoformat()}.csv"
    return Response(content="\ufeff" + output.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
