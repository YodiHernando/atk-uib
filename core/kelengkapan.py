"""Perhitungan kelengkapan checklist inventaris."""

from collections.abc import Iterable


def hitung_kelengkapan(
    item_ids: Iterable[int], item_diterima_ids: Iterable[int]
) -> str | None:
    """Kembalikan status kelengkapan; None berarti inventaris belum tersedia."""
    semua_item = set(item_ids)
    if not semua_item:
        return None
    diterima = set(item_diterima_ids)
    if diterima == semua_item:
        return "Lengkap"
    return "Tidak Lengkap"


def perlu_catatan(
    item_ids: Iterable[int],
    item_dibawa_ids: Iterable[int],
    *,
    pengembali: str | None = None,
    periksa_pengembali: bool = False,
) -> bool:
    """Catatan wajib jika checklist tidak penuh atau pengembali tidak diketahui."""
    semua_item = set(item_ids)
    item_terpilih = set(item_dibawa_ids)
    tanpa_pengembali = periksa_pengembali and not (pengembali or "").strip()
    return item_terpilih != semua_item or tanpa_pengembali
