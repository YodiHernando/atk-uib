"""Validasi waktu pengembalian manual untuk alur koreksi."""

from datetime import datetime

from config import WIB
from core.errors import WaktuTidakValidError
from core.waktu import pastikan_waktu_wib


def validasi_waktu_koreksi(
    *,
    waktu_kembali: datetime,
    diambil_pada: datetime,
    sekarang: datetime,
) -> datetime:
    """Validasi rentang waktu lalu kembalikan waktu dalam zona WIB."""
    try:
        pastikan_waktu_wib(waktu_kembali)
        pastikan_waktu_wib(diambil_pada)
        pastikan_waktu_wib(sekarang)
    except ValueError as exc:
        raise WaktuTidakValidError(str(exc)) from exc

    if waktu_kembali < diambil_pada:
        raise WaktuTidakValidError("Waktu kembali tidak boleh sebelum waktu ambil.")
    if waktu_kembali > sekarang:
        raise WaktuTidakValidError("Waktu kembali tidak boleh di masa depan.")
    return waktu_kembali.astimezone(WIB)
