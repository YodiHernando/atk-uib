"""Aplikasi FastAPI dan batas lifecycle database."""

from contextlib import asynccontextmanager
from pathlib import Path
import sqlite3

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.errors import APIError
from backend.routes import auth, jadwal, laporan, peminjaman, pengelolaan, ruangan, titipan
from config import DATABASE_PATH
from core.errors import AturanDomainError
from db import repository
from db.database import connect_database, initialize_database


STATUS_ERROR_DOMAIN = {
    "VALIDASI_GAGAL": 422,
    "WAKTU_TIDAK_VALID": 422,
    "AKUN_SUDAH_ADA": 409,
    "RUANGAN_TIDAK_DITEMUKAN": 404,
    "PEMINJAMAN_TIDAK_DITEMUKAN": 404,
    "RUANGAN_SEDANG_DIPINJAM": 409,
    "RUANGAN_DITITIP_SECURITY": 409,
    "TIDAK_ADA_PEMINJAMAN_AKTIF": 409,
    "PERLU_PILIH_SESI": 409,
    "SESI_BENTROK": 409,
    "SESI_TERAKHIR_AKTIF": 409,
    "STATUS_TIDAK_SESUAI": 409,
}


def create_app(database_path: str | Path = DATABASE_PATH) -> FastAPI:
    resolved_database_path = Path(database_path).resolve()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        resolved_database_path.parent.mkdir(parents=True, exist_ok=True)
        application.state.database_path = str(resolved_database_path)
        connection = connect_database(resolved_database_path)
        try:
            initialize_database(connection)
            seed_directory = Path(__file__).resolve().parent.parent / "data" / "seed"
            repository.muat_seed_jika_ruangan_kosong(connection, seed_directory)
        finally:
            connection.close()
        yield

    application = FastAPI(
        title="ATK UIB API",
        lifespan=lifespan,
        openapi_url="/api/openapi.json",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
    )
    application.include_router(auth.router, prefix="/api")
    application.include_router(ruangan.router, prefix="/api")
    application.include_router(peminjaman.router, prefix="/api")
    application.include_router(titipan.router, prefix="/api")
    application.include_router(jadwal.router, prefix="/api")
    application.include_router(laporan.router, prefix="/api")
    application.include_router(pengelolaan.router, prefix="/api")

    frontend_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    frontend_index = frontend_dist / "index.html"
    frontend_root = frontend_dist.resolve()
    if frontend_index.is_file():
        assets_directory = frontend_dist / "assets"
        if assets_directory.is_dir():
            application.mount(
                "/assets", StaticFiles(directory=assets_directory), name="frontend-assets"
            )

        @application.get("/", include_in_schema=False)
        async def frontend_home():
            return FileResponse(frontend_index)

        @application.get("/{frontend_path:path}", include_in_schema=False)
        async def frontend_fallback(frontend_path: str):
            if frontend_path == "api" or frontend_path.startswith("api/"):
                return JSONResponse(
                    status_code=404,
                    content={"kode_error": "TIDAK_DITEMUKAN", "pesan": "Endpoint tidak ditemukan."},
                )
            candidate = (frontend_dist / frontend_path).resolve()
            if candidate.is_relative_to(frontend_root) and candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(frontend_index)

    @application.exception_handler(APIError)
    async def api_error_handler(_request: Request, exc: APIError):
        return JSONResponse(
            status_code=exc.status_code,
            content={"kode_error": exc.kode_error, "pesan": exc.pesan},
        )

    @application.exception_handler(AturanDomainError)
    async def domain_error_handler(_request: Request, exc: AturanDomainError):
        return JSONResponse(
            status_code=STATUS_ERROR_DOMAIN.get(exc.kode_error, 422),
            content={"kode_error": exc.kode_error, "pesan": str(exc)},
        )

    @application.exception_handler(RequestValidationError)
    async def request_validation_handler(_request: Request, _exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content={
                "kode_error": "VALIDASI_GAGAL",
                "pesan": "Data yang dikirim belum lengkap atau formatnya tidak sesuai.",
            },
        )

    @application.exception_handler(StarletteHTTPException)
    async def http_error_handler(_request: Request, exc: StarletteHTTPException):
        if exc.status_code == 404:
            code, message = "TIDAK_DITEMUKAN", "Endpoint tidak ditemukan."
        elif exc.status_code == 405:
            code, message = "METODE_TIDAK_DIDUKUNG", "Metode request tidak didukung."
        else:
            code, message = "STATUS_TIDAK_SESUAI", "Request tidak dapat diproses."
        return JSONResponse(
            status_code=exc.status_code,
            content={"kode_error": code, "pesan": message},
        )

    @application.exception_handler(sqlite3.IntegrityError)
    async def integrity_error_handler(_request: Request, exc: sqlite3.IntegrityError):
        if "UNIQUE constraint failed: peminjaman.kode_cari" in str(exc):
            return JSONResponse(
                status_code=409,
                content={
                    "kode_error": "RUANGAN_SEDANG_DIPINJAM",
                    "pesan": "Ruangan sedang dipinjam. Muat ulang status ruangan.",
                },
            )
        return JSONResponse(
            status_code=500,
            content={
                "kode_error": "INTERNAL_ERROR",
                "pesan": "Data tidak dapat disimpan.",
            },
        )

    @application.exception_handler(Exception)
    async def internal_error_handler(_request: Request, _exc: Exception):
        return JSONResponse(
            status_code=500,
            content={
                "kode_error": "INTERNAL_ERROR",
                "pesan": "Terjadi kesalahan internal.",
            },
        )

    return application


app = create_app()
