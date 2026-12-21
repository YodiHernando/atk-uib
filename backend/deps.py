"""Dependency untuk koneksi per request dan validasi cookie login."""

from dataclasses import dataclass
from datetime import datetime
import sqlite3
from typing import Iterator

from fastapi import Depends, Request

from backend.errors import APIError
from backend.security import hash_token
from config import NAMA_COOKIE_LOGIN, WIB
from db import repository
from db.database import connect_database


@dataclass(frozen=True)
class PetugasLogin:
    id: int
    username: str
    nama: str
    token_hash: str


def get_database(request: Request) -> Iterator[sqlite3.Connection]:
    connection = connect_database(request.app.state.database_path)
    try:
        yield connection
    finally:
        connection.close()


def get_petugas_login(
    request: Request,
    connection: sqlite3.Connection = Depends(get_database),
) -> PetugasLogin:
    token = request.cookies.get(NAMA_COOKIE_LOGIN)
    if not token:
        raise APIError("TIDAK_LOGIN", "Silakan login untuk melanjutkan.", 401)
    token_hash = hash_token(token)
    now = datetime.now(WIB).isoformat(timespec="seconds")
    petugas = repository.cari_petugas_dari_sesi(
        connection,
        token_hash=token_hash,
        sekarang=now,
    )
    if petugas is None:
        raise APIError("TIDAK_LOGIN", "Sesi Anda sudah berakhir.", 401)
    return PetugasLogin(
        id=int(petugas["id"]),
        username=str(petugas["username"]),
        nama=str(petugas["nama"]),
        token_hash=token_hash,
    )
