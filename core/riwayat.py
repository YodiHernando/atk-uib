"""Penanda riwayat dihitung dari fakta transaksi, bukan disimpan terpisah."""


def buat_penanda_riwayat(
    *, cara_tutup: str | None, kelengkapan: str | None, sesi: list[dict[str, object]],
    input_susulan: bool = False, dihapus: bool = False,
) -> list[str]:
    penanda: list[str] = []
    if input_susulan:
        penanda.append("Input Susulan")
    if dihapus:
        penanda.append("Dihapus")
    if cara_tutup == "titip_security":
        penanda.append("Titip Security")
    elif cara_tutup == "serah_terima":
        penanda.append("Serah Terima")
    elif cara_tutup == "koreksi":
        penanda.append("Dikoreksi")
    elif cara_tutup == "hilang":
        penanda.append("Hilang")

    if kelengkapan == "Tidak Lengkap":
        penanda.append("Tidak Lengkap")

    label_sesi = {
        "ambil_lebih_awal": "Ambil Lebih Awal",
        "tambahan": "Sesi Tambahan",
        "tidak_terjadwal": "Tidak Terjadwal",
    }
    for item in sesi:
        label = label_sesi.get(str(item.get("penanda")))
        if label and label not in penanda:
            penanda.append(label)
        if item.get("status") == "dibatalkan" and "Sesi Dibatalkan" not in penanda:
            penanda.append("Sesi Dibatalkan")
    return penanda
