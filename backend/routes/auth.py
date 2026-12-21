"""Endpoint setup, login, logout, dan identitas petugas."""

from datetime import datetime, timedelta
import sqlite3

from fastapi import APIRouter, Depends, Response

from backend.deps import PetugasLogin, get_database, get_petugas_login
from backend.errors import APIError
from backend.schemas import LoginRequest, SetupRequest
from backend.security import buat_token_login, hash_password, hash_token, verifikasi_password
from config import MASA_BERLAKU_SESI_JAM, NAMA_COOKIE_LOGIN, WIB
from db import repository


router = APIRouter(prefix="/auth", tags=["Autentikasi"])


@router.get("/status")
def status_autentikasi(connection: sqlite3.Connection = Depends(get_database)):
    return {"perlu_setup": repository.status_setup(connection)}


@router.post("/setup", status_code=201)
def setup_petugas(
    data: SetupRequest,
    connection: sqlite3.Connection = Depends(get_database),
):
    username = data.username.strip()
    nama = data.nama.strip()
    if not username or not nama:
        raise APIError("VALIDASI_GAGAL", "Username dan nama wajib diisi.", 422)
    try:
        petugas_id = repository.buat_petugas(
            connection,
            username=username,
            nama=nama,
            password_hash=hash_password(data.password),
            dibuat_pada=datetime.now(WIB).isoformat(timespec="seconds"),
        )
    except sqlite3.IntegrityError as exc:
        raise APIError("AKUN_SUDAH_ADA", "Akun petugas pertama sudah dibuat.", 409) from exc
    return {"petugas": {"id": petugas_id, "username": username, "nama": nama}}


@router.post("/login")
def login(
    data: LoginRequest,
    response: Response,
    connection: sqlite3.Connection = Depends(get_database),
):
    petugas = repository.cari_petugas_username(connection, data.username.strip())
    if petugas is None or not verifikasi_password(data.password, str(petugas["password_hash"])):
        raise APIError("LOGIN_GAGAL", "Username atau password salah.", 401)

    token = buat_token_login()
    token_hash = hash_token(token)
    sekarang = datetime.now(WIB)
    expires = sekarang + timedelta(hours=MASA_BERLAKU_SESI_JAM)
    repository.buat_sesi_login(
        connection,
        petugas_id=int(petugas["id"]),
        token_hash=token_hash,
        kedaluwarsa_pada=expires.isoformat(timespec="seconds"),
    )
    response.set_cookie(
        key=NAMA_COOKIE_LOGIN,
        value=token,
        max_age=int(timedelta(hours=MASA_BERLAKU_SESI_JAM).total_seconds()),
        httponly=True,
        secure=False,
        samesite="lax",
        path="/",
    )
    return {
        "petugas": {
            "id": int(petugas["id"]),
            "username": str(petugas["username"]),
            "nama": str(petugas["nama"]),
        }
    }


@router.post("/logout")
def logout(
    response: Response,
    petugas: PetugasLogin = Depends(get_petugas_login),
    connection: sqlite3.Connection = Depends(get_database),
):
    repository.hapus_sesi_login(connection, petugas.token_hash)
    response.delete_cookie(
        key=NAMA_COOKIE_LOGIN,
        path="/",
        httponly=True,
        samesite="lax",
    )
    return {"pesan": "Logout berhasil."}


@router.get("/me")
def petugas_saat_ini(petugas: PetugasLogin = Depends(get_petugas_login)):
    return {"id": petugas.id, "username": petugas.username, "nama": petugas.nama}
