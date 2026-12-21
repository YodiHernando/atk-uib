
















"""Konstanta bisnis dan waktu aplikasi ATK UIB."""

from pathlib import Path
from zoneinfo import ZoneInfo


TOLERANSI_AMBIL_AWAL_MENIT = 60
AMBANG_PILIH_SESI_MENIT = 10
JAM_TUTUP_BAAK = "22:00"
ZONA_WAKTU = "Asia/Jakarta"
WIB = ZoneInfo(ZONA_WAKTU)
NAMA_COOKIE_LOGIN = "atk_uib_sesi"
MASA_BERLAKU_SESI_JAM = 12
DATABASE_PATH = Path(__file__).resolve().parent / "data" / "atk_uib.sqlite3"
