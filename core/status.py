"""Perhitungan status ATK dan batas peminjaman aktif."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Iterable

from core.errors import TidakAdaSesiAktifError, ValidasiGagalError
from core.waktu import pastikan_waktu_wib


class StatusATK(StrEnum):
    TERSEDIA = "Tersedia"
    DIPINJAM = "Dipinjam"
    BELUM_KEMBALI = "Belum Kembali"
    DITITIP_SECURITY = "Dititip Security"


@dataclass(frozen=True)
class SesiPeminjaman:
    peminjaman_sesi_id: int
    mulai: datetime
    selesai: datetime
    status: str = "aktif"
    alasan_batal: str | None = None


def hitung_status_atk(
    *,
    ada_peminjaman_aktif: bool,
    ada_titipan_belum_diterima: bool,
    sekarang: datetime,
    batas_belum_kembali: datetime | None,
) -> StatusATK:
    """Hitung status dengan prioritas titipan, peminjaman, lalu tersedia."""
    if ada_titipan_belum_diterima:
        return StatusATK.DITITIP_SECURITY
    if not ada_peminjaman_aktif:
        return StatusATK.TERSEDIA
    if batas_belum_kembali is None:
        raise ValidasiGagalError("Peminjaman aktif harus memiliki batas sesi.")
    pastikan_waktu_wib(sekarang)
    pastikan_waktu_wib(batas_belum_kembali)
    if sekarang > batas_belum_kembali:
        return StatusATK.BELUM_KEMBALI
    return StatusATK.DIPINJAM


def hitung_batas_belum_kembali(
    sesi_peminjaman: Iterable[SesiPeminjaman],
) -> datetime:
    """Ambil waktu selesai paling akhir dari sesi berstatus aktif."""
    sesi_aktif = [sesi for sesi in sesi_peminjaman if sesi.status == "aktif"]
    if not sesi_aktif:
        raise TidakAdaSesiAktifError("Peminjaman harus memiliki sesi aktif.")
    for sesi in sesi_aktif:
        pastikan_waktu_wib(sesi.selesai)
    return max(sesi.selesai for sesi in sesi_aktif)
