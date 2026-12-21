"""Normalisasi kode pencarian tanpa mengubah kode asli yang disimpan."""


def normalisasi_kode_ruangan(kode_ruangan: str) -> str:
    """Huruf besarkan kode dan buang whitespace serta tanda hubung ASCII."""
    if not isinstance(kode_ruangan, str):
        raise TypeError("kode_ruangan harus berupa teks")
    return "".join(kode_ruangan.upper().split()).replace("-", "")
