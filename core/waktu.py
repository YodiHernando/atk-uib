"""Validasi objek waktu domain terhadap kontrak WIB."""

from datetime import datetime

from config import WIB
from core.errors import ValidasiGagalError


def pastikan_waktu_wib(nilai: datetime) -> None:
    """Pastikan datetime memiliki offset yang berlaku untuk Asia/Jakarta."""
    if nilai.tzinfo is None or nilai.utcoffset() is None:
        raise ValidasiGagalError("Waktu harus menyertakan offset zona waktu.")
    if nilai.utcoffset() != WIB.utcoffset(nilai):
        raise ValidasiGagalError("Waktu harus menggunakan zona Asia/Jakarta (WIB).")
