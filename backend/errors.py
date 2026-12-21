"""Pembungkus error agar semua kegagalan API memakai kontrak yang sama."""


class APIError(Exception):
    def __init__(self, kode_error: str, pesan: str, status_code: int):
        super().__init__(pesan)
        self.kode_error = kode_error
        self.pesan = pesan
        self.status_code = status_code
