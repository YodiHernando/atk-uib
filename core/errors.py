"""Kesalahan aturan domain dengan kode yang dapat dipetakan ke respons API."""


class AturanDomainError(ValueError):
    kode_error = "VALIDASI_GAGAL"


class ValidasiGagalError(AturanDomainError):
    kode_error = "VALIDASI_GAGAL"


class WaktuTidakValidError(AturanDomainError):
    kode_error = "WAKTU_TIDAK_VALID"


class StatusTidakSesuaiError(AturanDomainError):
    kode_error = "STATUS_TIDAK_SESUAI"


class SesiTerakhirAktifError(AturanDomainError):
    kode_error = "SESI_TERAKHIR_AKTIF"


class SesiBentrokError(AturanDomainError):
    kode_error = "SESI_BENTROK"


class TidakAdaSesiAktifError(AturanDomainError):
    kode_error = "STATUS_TIDAK_SESUAI"


class RuanganTidakDitemukanError(AturanDomainError):
    kode_error = "RUANGAN_TIDAK_DITEMUKAN"


class RuanganSedangDipinjamError(AturanDomainError):
    kode_error = "RUANGAN_SEDANG_DIPINJAM"


class RuanganDititipSecurityError(AturanDomainError):
    kode_error = "RUANGAN_DITITIP_SECURITY"


class TidakAdaPeminjamanAktifError(AturanDomainError):
    kode_error = "TIDAK_ADA_PEMINJAMAN_AKTIF"


class PeminjamanTidakDitemukanError(AturanDomainError):
    kode_error = "PEMINJAMAN_TIDAK_DITEMUKAN"


class AkunSudahAdaError(AturanDomainError):
    kode_error = "AKUN_SUDAH_ADA"
