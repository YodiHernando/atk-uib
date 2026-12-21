"""Pemilihan sesi jadwal mengikuti urutan aturan PRD bagian 7."""

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Iterable

from config import (
    AMBANG_PILIH_SESI_MENIT,
    JAM_TUTUP_BAAK,
    TOLERANSI_AMBIL_AWAL_MENIT,
)
from core.errors import (
    SesiBentrokError,
    SesiTerakhirAktifError,
    StatusTidakSesuaiError,
    ValidasiGagalError,
)
from core.status import SesiPeminjaman
from core.waktu import pastikan_waktu_wib


@dataclass(frozen=True)
class SesiJadwal:
    jadwal_id: int
    jenis: str
    judul: str
    pengampu: str
    mulai: datetime
    selesai: datetime
    kelas_peserta: str | None = None


@dataclass(frozen=True)
class SesiTerpilih:
    sesi: SesiJadwal
    penanda: str


@dataclass(frozen=True)
class HasilPenentuanSesi:
    sesi_terpilih: tuple[SesiTerpilih, ...] = ()
    perlu_pilih_sesi: bool = False
    sesi_ambigu: tuple[SesiJadwal, ...] = ()
    penyebab: str | None = None


@dataclass(frozen=True)
class SesiManual:
    mulai: datetime
    selesai: datetime
    keterangan: str
    penanda: str = "tidak_terjadwal"


def tentukan_sesi(
    *,
    sekarang: datetime,
    sesi_kuliah: Iterable[SesiJadwal],
    kegiatan: Iterable[SesiJadwal],
) -> HasilPenentuanSesi:
    """Pilih sesi otomatis atau minta petugas memilih sesi secara manual.

    Masukan berisi jadwal pada ruangan dan tanggal yang sama. Bentrok pada
    jadwal mana pun membuat pemilihan wajib, sesuai aturan PRD.
    """
    pastikan_waktu_wib(sekarang)
    kuliah = _sesi_hari_ini(sekarang, sesi_kuliah)
    acara = _sesi_hari_ini(sekarang, kegiatan)
    semua_sesi = sorted((*kuliah, *acara), key=lambda sesi: sesi.mulai)

    sesi_ambigu = _cari_sesi_ambigu(sekarang, semua_sesi)
    if sesi_ambigu:
        return HasilPenentuanSesi(
            perlu_pilih_sesi=True,
            sesi_ambigu=sesi_ambigu,
            penyebab="ambigu",
        )

    if _ada_bentrok(semua_sesi):
        return HasilPenentuanSesi(
            perlu_pilih_sesi=True,
            penyebab="jadwal_bentrok",
        )

    for grup in (kuliah, acara):
        sedang_berlangsung = [
            sesi for sesi in grup if sesi.mulai <= sekarang < sesi.selesai
        ]
        if sedang_berlangsung:
            return HasilPenentuanSesi(
                sesi_terpilih=(SesiTerpilih(sedang_berlangsung[0], "pasti"),)
            )

        sesi_berikutnya = [
            sesi
            for sesi in grup
            if timedelta(0) <= sesi.mulai - sekarang
            <= timedelta(minutes=TOLERANSI_AMBIL_AWAL_MENIT)
        ]
        if sesi_berikutnya:
            sesi = min(sesi_berikutnya, key=lambda kandidat: kandidat.mulai)
            return HasilPenentuanSesi(
                sesi_terpilih=(SesiTerpilih(sesi, "ambil_lebih_awal"),)
            )

    return HasilPenentuanSesi()


def buat_sesi_manual(
    *,
    sekarang: datetime,
    keterangan: str,
    mulai: datetime | None = None,
    selesai: datetime | None = None,
) -> SesiManual:
    """Buat sesi tidak terjadwal dengan waktu selesai default jam tutup BAAK."""
    pastikan_waktu_wib(sekarang)
    awal = mulai or sekarang
    pastikan_waktu_wib(awal)
    akhir = selesai or datetime.combine(
        awal.date(), time.fromisoformat(JAM_TUTUP_BAAK), tzinfo=awal.tzinfo
    )
    pastikan_waktu_wib(akhir)
    if not keterangan.strip():
        raise ValidasiGagalError("Keterangan sesi manual wajib diisi.")
    if akhir <= awal:
        raise ValidasiGagalError("Selesai sesi manual harus setelah waktu mulai.")
    return SesiManual(
        mulai=awal,
        selesai=akhir,
        keterangan=keterangan.strip(),
    )


def validasi_sesi_tidak_bentrok(
    *,
    mulai: datetime,
    selesai: datetime,
    sesi_aktif: Iterable[SesiPeminjaman],
) -> None:
    """Tolak sesi baru yang beririsan dengan sesi aktif peminjaman."""
    pastikan_waktu_wib(mulai)
    pastikan_waktu_wib(selesai)
    if selesai <= mulai:
        raise ValidasiGagalError("Selesai sesi harus setelah waktu mulai.")
    for sesi in sesi_aktif:
        if sesi.status != "aktif":
            continue
        pastikan_waktu_wib(sesi.mulai)
        pastikan_waktu_wib(sesi.selesai)
        if mulai < sesi.selesai and sesi.mulai < selesai:
            raise SesiBentrokError("Sesi baru bertabrakan dengan sesi aktif.")


def cari_sesi_bentrok(sesi: Iterable[SesiJadwal]) -> set[int]:
    """Kembalikan ID semua jadwal yang waktunya beririsan dalam satu ruangan."""
    daftar = tuple(sesi)
    bentrok: set[int] = set()
    for item in daftar:
        pastikan_waktu_wib(item.mulai)
        pastikan_waktu_wib(item.selesai)
        if item.selesai <= item.mulai:
            raise ValidasiGagalError("Waktu selesai sesi harus setelah waktu mulai.")
    for index, pertama in enumerate(daftar):
        for kedua in daftar[index + 1:]:
            if pertama.mulai < kedua.selesai and kedua.mulai < pertama.selesai:
                bentrok.update((pertama.jadwal_id, kedua.jadwal_id))
    return bentrok


def batalkan_sesi(
    *,
    peminjaman_sesi_id: int,
    sesi_peminjaman: Iterable[SesiPeminjaman],
    alasan: str,
    peminjaman_aktif: bool,
) -> tuple[SesiPeminjaman, ...]:
    """Validasi pembatalan dan kembalikan salinan sesi dengan status baru."""
    if not alasan.strip():
        raise ValidasiGagalError("Alasan pembatalan sesi wajib diisi.")
    if not peminjaman_aktif:
        raise StatusTidakSesuaiError("Sesi hanya dapat dibatalkan pada peminjaman aktif.")

    sesi = tuple(sesi_peminjaman)
    target = next(
        (item for item in sesi if item.peminjaman_sesi_id == peminjaman_sesi_id),
        None,
    )
    if target is None or target.status != "aktif":
        raise StatusTidakSesuaiError("Sesi tidak aktif pada peminjaman ini.")

    jumlah_aktif = sum(item.status == "aktif" for item in sesi)
    if jumlah_aktif <= 1:
        raise SesiTerakhirAktifError("Sesi aktif terakhir tidak dapat dibatalkan.")

    return tuple(
        SesiPeminjaman(
            peminjaman_sesi_id=item.peminjaman_sesi_id,
            mulai=item.mulai,
            selesai=item.selesai,
            status="dibatalkan" if item.peminjaman_sesi_id == peminjaman_sesi_id else item.status,
            alasan_batal=alasan.strip()
            if item.peminjaman_sesi_id == peminjaman_sesi_id
            else item.alasan_batal,
        )
        for item in sesi
    )


def _sesi_hari_ini(
    sekarang: datetime, sesi: Iterable[SesiJadwal]
) -> tuple[SesiJadwal, ...]:
    hasil = tuple(sesi)
    for item in hasil:
        pastikan_waktu_wib(item.mulai)
        pastikan_waktu_wib(item.selesai)
        if item.mulai >= item.selesai:
            raise ValidasiGagalError("Waktu selesai sesi harus setelah waktu mulai.")
    return tuple(item for item in hasil if item.mulai.date() == sekarang.date())


def _cari_sesi_ambigu(
    sekarang: datetime, sesi: list[SesiJadwal]
) -> tuple[SesiJadwal, ...]:
    batas_selesai = timedelta(minutes=AMBANG_PILIH_SESI_MENIT)
    batas_mulai = timedelta(minutes=TOLERANSI_AMBIL_AWAL_MENIT)
    ambigu: dict[int, SesiJadwal] = {}
    for saat_ini in sesi:
        sisa = saat_ini.selesai - sekarang
        if not timedelta(0) <= sisa <= batas_selesai:
            continue
        for berikutnya in sesi:
            jeda = berikutnya.mulai - sekarang
            if berikutnya.jadwal_id == saat_ini.jadwal_id:
                continue
            if timedelta(0) <= jeda <= batas_mulai:
                ambigu[saat_ini.jadwal_id] = saat_ini
                ambigu[berikutnya.jadwal_id] = berikutnya
    return tuple(sorted(ambigu.values(), key=lambda item: item.mulai))


def _ada_bentrok(sesi: list[SesiJadwal]) -> bool:
    berdasarkan_mulai = sorted(sesi, key=lambda item: item.mulai)
    for indeks, sesi_ini in enumerate(berdasarkan_mulai):
        for sesi_berikutnya in berdasarkan_mulai[indeks + 1 :]:
            if sesi_berikutnya.mulai >= sesi_ini.selesai:
                break
            return True
    return False
