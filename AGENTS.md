# AGENTS.md — Panduan kerja ATK UIB (React + FastAPI)

Dokumen ini berlaku untuk seluruh folder proyek. Prompt awal dan `PRD.md` adalah acuan utama. Jika ada perbedaan, ikuti prompt awal dan catat perbedaannya di README.

## Ringkasan proyek
- Aplikasi web lokal untuk petugas BAAK yang mencatat peminjaman dan pengembalian ATK per ruangan.
- Backend: Python 3.11+, FastAPI, Pydantic, SQLite lewat `sqlite3`.
- Frontend: React + Vite (JavaScript/JSX), React Router, SweetAlert2, CSS biasa.
- Syarat tugas: seluruh logika bisnis, autentikasi, dan akses database berada di Python.
- Tidak ada barcode atau scanner. Input utama adalah kode ruangan (misalnya `A408`).
- Streamlit tidak dipakai. `app.py` dan folder `ui/` diabaikan dan tidak boleh dihapus tanpa izin.
- Dokumen acuan: `PRD.md` (produk dan kontrak API) dan `DESIGN.md` (tampilan).

## Pembagian tanggung jawab (wajib)
- **Python:** autentikasi, validasi input, aturan sesi, status, batas, kelengkapan, waktu, normalisasi kode, SQL, dan ekspor CSV.
- **React:** menampilkan data, mengumpulkan input, memanggil `/api`, dan menampilkan dialog konfirmasi serta hasil.
- Frontend tidak menghitung status, sesi, batas, kelengkapan, atau tanggal bisnis. Jika butuh hasil itu, minta dari API.
- Semua SQL berada di `db/repository.py`. Tidak ada SQL di route FastAPI maupun di React.
- Aturan murni berada di `core/`. Konstanta waktu dan toleransi berada di `config.py`.

## Aturan domain yang tidak boleh dilanggar
- Satu ruangan hanya boleh memiliki satu peminjaman aktif. Dijaga di `core/` dan oleh unique index di database. Perubahan yang melemahkan salah satunya tidak boleh dilakukan.
- Ambil hanya boleh saat status Tersedia.
- Batalkan sesi tidak boleh membuat peminjaman aktif tanpa sesi aktif. Sesi aktif terakhir tidak bisa dibatalkan.
- Koreksi tidak boleh menutup peminjaman dengan cara titip security.
- Hilang bukan status ATK. Status ATK tetap empat nilai: Tersedia, Dipinjam, Belum Kembali, dan Dititip Security.
- Serah terima, koreksi, tutup hilang, tambah sesi, dan batalkan sesi berjalan dalam satu transaksi.
- Sesi disalin ke `peminjaman_sesi` saat dicakup. Perubahan jadwal tidak boleh mengubah riwayat.
- Pengembalian tanpa pengembali wajib memiliki catatan.
- Titipan tidak bisa dipinjam sampai Diterima BAAK.
- Log transaksi tidak dihapus permanen dari UI.
- Penanda di riwayat dihitung dari data, kecuali Input Susulan yang disimpan.
- Jangan menambahkan fitur tambah jadwal dari UI tanpa persetujuan.

## Sebelum mengubah kode
1. Baca `PRD.md`, `DESIGN.md`, `docs/API.md`, dan file yang berkaitan dengan tugas.
2. Periksa file target. Jangan menimpa file yang sudah ada tanpa instruksi.
3. Jelaskan rencana singkat sebelum perubahan besar.
4. Batasi perubahan pada fase dan kebutuhan yang diminta.
5. Jika kebutuhan tidak jelas, cari dulu di PRD. Tanya hanya jika asumsinya berdampak besar.

## Kontrak API
- Semua endpoint berada di bawah `/api`.
- Field JSON memakai `snake_case`. Jangan mengubahnya menjadi `camelCase` di frontend.
- Waktu memakai ISO 8601 dengan offset `+07:00`. Frontend menampilkan waktu dalam zona `Asia/Jakarta`.
- Respons gagal selalu berbentuk `{"kode_error": "...", "pesan": "..."}` dengan HTTP status yang sesuai.
- Pemanggilan API hanya lewat `frontend/src/api.js`. Komponen tidak memanggil `fetch` langsung.
- Setiap perubahan endpoint wajib diperbarui di `docs/API.md` dan `PRD.md` bagian 10 dalam perubahan yang sama.

## Keamanan
- Password disimpan dengan PBKDF2 (`hashlib.pbkdf2_hmac`), tidak pernah sebagai teks biasa.
- Token login dibuat dengan modul `secrets`, lalu disimpan sebagai hash di tabel `sesi_login`.
- Cookie login bersifat HTTP-only dan memakai `SameSite=Lax`.
- Jangan menyimpan token, password, atau kredensial di `localStorage` atau `sessionStorage`.
- Semua endpoint kecuali `auth/status`, `auth/setup`, dan `auth/login` wajib memiliki cookie valid. Tanpa cookie valid, balas 401.
- Semua perubahan data memakai POST, PUT, atau DELETE. Jangan mengubah data lewat GET.
- Validasi di backend untuk waktu, kode ruangan, sesi, alasan, dan panjang teks. Validasi di frontend hanya untuk pengalaman pengguna.
- Jangan mengirim traceback, hash password, atau detail internal dalam respons API.

## Database dan data
- Tes memakai database sementara (modul `tempfile`). Tes tidak boleh membuka `data/atkscan.db`.
- Jangan membuka, membaca, mengubah, atau menimpa `data/atkscan.db` tanpa instruksi yang jelas.
- Operasi tulis berjalan dalam transaksi `BEGIN IMMEDIATE`.
- Seed dari `data/seed/` hanya dimuat jika tabel `ruangan` kosong.

## Frontend
- Dependensi yang disetujui: `react`, `react-dom`, `react-router-dom`, `sweetalert2`, dan paket bawaan template Vite.
- Dilarang tanpa persetujuan: CDN, font eksternal, UI library (MUI, Bootstrap, Tailwind), Redux, React Query, dan Vitest.
- Konfirmasi tindakan penting dan hasil aksi memakai SweetAlert2. Hasil tidak hilang otomatis.
- Tombol simpan dinonaktifkan selama request berjalan untuk mencegah klik ganda.
- Refresh pada route React di build produksi tidak boleh menghasilkan 404.

## Dependensi, perintah, dan validasi
- Dependensi Python yang disetujui: `fastapi`, `uvicorn`, `pydantic`, `httpx` (hanya untuk tes API). Dependensi lain harus disetujui dulu.
- Install backend: `python -m pip install -r requirements.txt`
- Install frontend (dari folder `frontend/`): `npm.cmd install`
- Jalankan backend: `python -m uvicorn backend.main:app --reload --port 8000`
- Jalankan frontend (dari folder `frontend/`): `npm.cmd run dev`
- Build frontend: `npm.cmd run build`
- Tes: `python -m unittest discover -s tests -v`
- Jangan mengklaim tes, build, atau pemeriksaan browser berhasil jika belum dijalankan.
- Laporkan hasil secara terpisah: tes `core/` dan `db/`, tes API, build frontend, dan pemeriksaan manual di browser.

## Urutan kerja
- Kerjakan per fase sesuai prompt awal.
- Setelah tiap fase, laporkan file yang berubah, perintah yang dijalankan beserta hasilnya, dan bagian yang belum diuji.
- Berhenti dan tunggu persetujuan sebelum fase berikutnya.
- Route API didefinisikan sebelum fallback React. Fallback tidak boleh menangkap path `/api/*`.

## Penyerahan
- Perbarui `README.md` jika perintah atau kebutuhan operasional berubah.
- Perbarui `PRD.md` untuk perubahan aturan produk dan `DESIGN.md` untuk perubahan tampilan.
- Sebelum selesai, sebutkan file yang berubah, tes yang dijalankan, dan keterbatasan (misalnya belum ada tes frontend).
- Jika folder tidak memakai Git, nyatakan bahwa pemeriksaan diff tidak tersedia.