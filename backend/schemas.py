"""Skema request API; aturan bisnis tetap berada di Python domain/repository."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class SetupRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    nama: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=256)


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=256)


class SesiManualRequest(BaseModel):
    mulai: datetime
    selesai: datetime
    keterangan: str = Field(min_length=1, max_length=200)


class AmbilRequest(BaseModel):
    kode_ruangan: str = Field(min_length=1, max_length=40)
    peminjam: str = Field(min_length=1, max_length=120)
    catatan: str = Field(default="", max_length=500)
    item_dibawa: list[int] = Field(default_factory=list)
    jadwal_ids: list[int] = Field(default_factory=list)
    sesi_manual: SesiManualRequest | None = None


class KembaliRequest(BaseModel):
    item_diterima: list[int] = Field(default_factory=list)
    pengembali: str = Field(default="", max_length=120)
    kondisi: str = Field(default="", max_length=200)
    cara: Literal["kembali", "titip_security"] = "kembali"
    catatan: str = Field(default="", max_length=500)


class SerahTerimaRequest(BaseModel):
    peminjam_baru: str = Field(min_length=1, max_length=120)
    item_dibawa: list[int] = Field(default_factory=list)
    jadwal_ids: list[int] = Field(default_factory=list)
    sesi_manual: SesiManualRequest | None = None
    kondisi: str = Field(default="", max_length=200)
    catatan: str = Field(default="", max_length=500)


class KoreksiRequest(BaseModel):
    waktu_kembali: datetime
    item_diterima: list[int] = Field(default_factory=list)
    pengembali: str = Field(default="", max_length=120)
    kondisi: str = Field(default="", max_length=200)
    alasan: str = Field(min_length=1, max_length=500)


class HilangRequest(BaseModel):
    item_diterima: list[int] = Field(default_factory=list)
    alasan: str = Field(min_length=10, max_length=500)


class TambahSesiRequest(BaseModel):
    jadwal_id: int | None = None
    sesi_manual: SesiManualRequest | None = None


class BatalkanSesiRequest(BaseModel):
    peminjaman_sesi_id: int
    alasan: str = Field(min_length=1, max_length=500)


class TerimaTitipanRequest(BaseModel):
    sudah_diperiksa: bool


class UbahPeminjamanRequest(BaseModel):
    peminjam: str | None = Field(default=None, min_length=1, max_length=120)
    catatan_ambil: str | None = Field(default=None, max_length=500)
    alasan: str = Field(min_length=1, max_length=500)


class HapusPeminjamanRequest(BaseModel):
    alasan: str = Field(min_length=1, max_length=500)


class RuanganRequest(BaseModel):
    kode_ruangan: str = Field(min_length=1, max_length=40)
    nama: str = Field(min_length=1, max_length=120)
    gedung: str = Field(min_length=1, max_length=40)
    jenis: str = Field(min_length=1, max_length=80)
    kapasitas: int | None = Field(default=None, ge=1, le=10000)
    jenis_ac: str | None = Field(default=None, max_length=120)
    perangkat_tayang: str | None = Field(default=None, max_length=120)


class InventarisRequest(BaseModel):
    nama: str = Field(min_length=1, max_length=120)
    jumlah: int = Field(ge=0, le=10000)


class ImporCSVRequest(BaseModel):
    nama_file: str = Field(min_length=1, max_length=100)
    isi: str = Field(min_length=1, max_length=2_000_000)
