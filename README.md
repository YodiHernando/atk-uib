# ATK UIB

**Sistem pencatatan peminjaman alat tulis kantor per ruangan untuk petugas BAAK Universitas Internasional Batam.**

ATK UIB membantu petugas mencatat siapa yang meminjam paket ATK, sesi yang digunakan, barang yang dibawa, dan waktu pengembaliannya. Jadwal dapat dipilih dari data yang tersedia atau dicatat sebagai sesi manual, misalnya untuk kelas pengganti.

Aturan bisnis, autentikasi, validasi, dan akses database dijalankan oleh backend Python. React bertugas menampilkan data, mengumpulkan input, dan berkomunikasi dengan API.

## Informasi UAS

| Keterangan | Detail |
|---|---|
| Mata kuliah | Teknik Pemrograman |
| Kelas | 1SIMD |
| Kelompok | Kelompok 1 |

### Anggota kelompok

- Yodi Hernando — 2631104
- Bintang Jordan — 2631022
- Diaz Fadel Muahammad — 2631197
- Richard Leonardo Lim — 2631094

## Fitur

- Setup akun petugas pertama, login, dan logout.
- Cari ruangan dan lihat inventaris serta jadwal sesi.
- Catat pengambilan ATK menggunakan sesi jadwal atau sesi manual.
- Catat pengembalian dengan checklist kelengkapan, kondisi, dan pengembali.
- Serah terima paket kepada peminjam berikutnya.
- Catat koreksi pengembalian, tutup peminjaman sebagai hilang, serta tambah atau batalkan sesi.
- Catat paket titipan security dan konfirmasi penerimaan oleh BAAK.
- Lihat peminjaman aktif, riwayat per ruangan, dan jadwal harian.
- Unduh laporan transaksi dalam format CSV.
- Kelola ruangan dan inventaris, serta perbarui data melalui CSV.

Setiap ruangan memiliki satu paket dan hanya dapat mempunyai satu peminjaman aktif dalam satu waktu. Mahasiswa dan dosen tidak memiliki akun aplikasi; petugas BAAK yang mencatat transaksi.

## Teknologi

| Bagian | Teknologi | Penggunaan |
|---|---|---|
| Backend | Python 3.11+ | Aturan bisnis, autentikasi, validasi, dan API. |
| API | FastAPI | Menyediakan endpoint untuk komunikasi frontend dan backend. |
| Validasi | Pydantic | Memeriksa struktur dan nilai request API. |
| Database | SQLite melalui `sqlite3` | Menyimpan akun, ruangan, inventaris, jadwal, sesi, dan transaksi. |
| Frontend | React dengan JavaScript/JSX | Membuat halaman dan interaksi pengguna. |
| Navigasi | React Router | Mengatur perpindahan halaman tanpa memuat ulang seluruh aplikasi. |
| Dialog | SweetAlert2 | Menampilkan konfirmasi dan hasil tindakan. |
| Build frontend | Vite | Menjalankan server pengembangan dan menghasilkan frontend produksi. |

Penyimpanan password menggunakan PBKDF2 dari pustaka standar Python. Sesi login menggunakan token acak dan cookie HTTP-only.

## Persyaratan

- Windows dan PowerShell (perintah di bawah menggunakan `npm.cmd`).
- Python 3.11 atau lebih baru.
- Node.js yang mendukung Vite 8 dan npm.

## Instalasi dan menjalankan aplikasi

Buka PowerShell di folder proyek `ATKUIB`, lalu pasang dependensi backend:

```powershell
python -m pip install -r requirements.txt
```

Pasang dependensi frontend dan buat build produksi:

```powershell
cd frontend
npm.cmd install
npm.cmd run build
cd ..
```

Jalankan backend dari folder utama proyek:

```powershell
python -m uvicorn backend.main:app --reload --port 8000
```

Buka aplikasi di <http://127.0.0.1:8000>. Saat pertama kali dijalankan, buat akun petugas melalui halaman setup. Tidak ada username atau password bawaan.

Dokumentasi interaktif API tersedia di <http://127.0.0.1:8000/api/docs> setelah backend berjalan.

### Mode pengembangan frontend

Biarkan backend berjalan pada terminal pertama. Buka terminal kedua di folder proyek, lalu jalankan:

```powershell
cd frontend
npm.cmd run dev
```

Buka <http://127.0.0.1:5173>. Vite meneruskan request `/api` ke backend pada port 8000. Perubahan frontend akan tampil tanpa perlu membuat ulang build.

## Alur demo singkat

1. Buat akun petugas, logout, lalu login kembali.
2. Buka **Ambil ATK**, cari kode ruangan seperti `A408`, periksa inventaris dan sesi, isi peminjam, lalu simpan.
3. Buka detail peminjaman untuk melihat sesi, menambah sesi, atau melakukan serah terima.
4. Catat pengembalian biasa atau titip security. Untuk titipan, konfirmasi penerimaan melalui menu **Titipan security**.
5. Periksa transaksi di **ATK aktif** dan **Riwayat**, lalu unduh CSV melalui **Laporan**.

Sesi manual dapat dipakai saat jadwal tidak tersedia atau ada kelas pengganti. Fitur koreksi dan tutup sebagai hilang tersedia dari detail peminjaman.

## Data dan keamanan

- Database lokal dibuat otomatis di `data/atk_uib.sqlite3` dan berada di komputer yang menjalankan backend.
- Seed awal di `data/seed/` dimuat ketika tabel ruangan masih kosong.
- Pembaruan data terkelola dilakukan lewat menu **Pengelolaan** dengan file CSV yang sesuai.
- Jangan unggah database lokal, password, token, atau file konfigurasi rahasia ke repository publik. `.gitignore` proyek mengecualikan database, hasil build, cache lokal, dan workbook sumber.
- Aplikasi ini dirancang untuk penggunaan lokal pada satu komputer. Sinkronisasi database antar komputer, login mahasiswa/dosen, SSO, barcode, dan scanner tidak termasuk dalam ruang lingkup.

## Tes dan build

Jalankan tes backend dari folder utama proyek:

```powershell
python -m unittest discover -s tests -v
```

Jalankan build frontend dari folder `frontend`:

```powershell
npm.cmd run build
```

Tes backend memakai database sementara. Build frontend menghasilkan `frontend/dist`, yang disajikan oleh FastAPI.

## Struktur proyek

```text
backend/          Aplikasi FastAPI, autentikasi, validasi, dan route API
core/             Aturan bisnis Python
db/               Skema SQLite dan repository seluruh query database
data/seed/        Data awal dan CSV pembaruan
docs/API.md       Kontrak endpoint API
frontend/         Aplikasi React, konfigurasi Vite, dan CSS
tests/            Tes core, repository database, keamanan, dan API
config.py         Konstanta waktu dan konfigurasi database
PRD.md            Kebutuhan dan aturan produk
DESIGN.md         Pedoman sistem desain antarmuka
```
