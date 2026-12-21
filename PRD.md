# PRD — ATK UIB (React + FastAPI)

**Versi:** 4.0
**Platform:** aplikasi web lokal di satu komputer
**Bahasa UI:** Bahasa Indonesia
**Zona waktu:** Asia/Jakarta (WIB)
**Stack:** FastAPI + Pydantic + SQLite (Python); React + Vite (JavaScript/JSX)

## 1. Ringkasan
ATK UIB adalah aplikasi internal petugas BAAK untuk mencatat peminjaman ATK kelas: remote AC, remote proyektor atau Smart TV, spidol, penghapus, dan kadang kunci pintu. Setiap ruangan punya satu paket.

Mahasiswa menyebut kode ruangan dan identitasnya (NPM atau nama dosen). Petugas mengetik kode ruangan. Sistem menampilkan inventaris dan jadwal, menentukan sesi, lalu menyimpan transaksi.

Tujuan utamanya: jika ATK hilang, BAAK langsung tahu peminjam terakhir tanpa membuka buku agenda atau CCTV.

Seluruh aturan bisnis dijalankan di Python. React hanya menampilkan data dan mengirim input.

## 2. Istilah

| Istilah | Arti |
|---|---|
| Kode ruangan | Kode unik ruangan, misalnya `A408`. Disimpan apa adanya di `kode_ruangan`. Pencarian memakai `kode_cari`. |
| Kelas peserta | Kelas mahasiswa dalam jadwal, misalnya `1SIMD`. Hanya informasi, bukan kunci pencarian. |
| Paket | Seluruh ATK milik satu ruangan. |
| Sesi | Satu jadwal kuliah atau kegiatan di ruangan pada tanggal tertentu. Ada dua asal: **sesi jadwal** (dari data) dan **sesi manual** (kelas pengganti, diisi petugas). |
| Peminjaman | Satu kali paket dibawa keluar oleh satu peminjam, dari ambil sampai ditutup. Bisa mencakup beberapa sesi. |
| Peminjaman aktif | Peminjaman yang belum ditutup. Satu ruangan hanya boleh punya satu. |
| Serah terima | Menutup peminjaman lama dan membuka peminjaman baru dalam satu transaksi. |
| Titipan | Paket yang dititipkan ke security dan belum diterima BAAK. |
| Hilang | Barang yang tidak ditemukan setelah dicari. Peminjaman ditutup dengan cara `hilang`. Ini bukan status ATK. |

## 3. Masalah dan tujuan
Pencatatan di buku agenda lambat, mudah terlewat, dan sulit ditelusuri jika ada barang hilang. Nama kelas, dosen, dan waktu sering ditulis ulang padahal jadwal sudah tersedia.

Aplikasi harus:
- Mencatat ambil, kembali, serah terima, dan koreksi dengan langkah yang jelas.
- Menampilkan inventaris pada alur ambil dan kembali.
- Menentukan sesi dari jadwal dan menangani kasus sesi berurutan.
- Menjamin satu ruangan hanya dipinjam satu orang dalam satu waktu.
- Menunjukkan peminjam terakhir dan transaksi yang masih aktif.
- Meminta konfirmasi sebelum menyimpan, lalu menampilkan hasilnya.
- Mencatat petugas dan waktu untuk setiap perubahan.

## 4. Pengguna

| Pengguna | Cara menggunakan sistem |
|---|---|
| Petugas BAAK | Login, mencari ruangan, mencatat ambil, kembali, serah terima, koreksi, dan hilang, mengelola sesi peminjaman aktif, melihat riwayat, dan mengunduh laporan. |
| Mahasiswa/dosen | Menyebut kode ruangan dan NPM atau nama kepada petugas. Dosen cukup menyebut nama. Tidak memiliki akun. |
| Security | Menerima pengembalian setelah jam tutup dan mengantarnya ke BAAK keesokan paginya. BAAK mengonfirmasi penerimaan. |

Semua petugas yang berhasil login memiliki akses yang sama. Sistem tidak memiliki role terpisah.

## 5. Ruang lingkup

### 5.1 MVP
1. Setup akun petugas pertama, login, dan logout dengan konfirmasi.
2. **Ambil ATK:** cari ruangan, lihat inventaris dan sesi, pilih satu atau beberapa sesi, isi peminjam, simpan. Sesi manual untuk kelas pengganti.
3. **Kembalikan ATK:** checklist, kondisi, pengembali, dan pilihan kembali biasa atau titip security.
4. **Serah terima** ke peminjam berikutnya.
5. **Koreksi:** mencatat pengembalian yang sudah terjadi tetapi belum ter-scan, dengan waktu kembali manual.
6. **Tutup sebagai hilang:** barang tidak ditemukan. Ruangan kembali tersedia.
7. **Batalkan sesi** dan **Tambah sesi** pada peminjaman aktif.
8. **Diterima BAAK** untuk titipan security.
9. ATK aktif, riwayat per ruangan, jadwal hari itu (baca saja), dan laporan CSV.

### 5.2 Tahap 2
- Ubah data peminjaman (peminjam dan catatan) dengan alasan wajib.
- Hapus permanen transaksi tertutup dari Riwayat dengan alasan wajib. Sesi dan checklist terkait ikut dihapus; jejak audit tetap tersimpan.
- Tandai No Class dari jadwal hari ini sebelum ada yang mengambil.
- Kelola ruangan dan inventaris, termasuk mengganti barang yang hilang.
- Pembaruan data jadwal, kegiatan, dan ruangan dari CSV ke database yang sudah berisi.

### 5.3 Tahap 3
- Mode simulasi waktu untuk demo.
- Reset data dummy dengan dua kali konfirmasi. Akun petugas tetap ada.

### 5.4 Tidak termasuk
- Login mahasiswa/dosen, portal mandiri, dan integrasi Akademik/SSO.
- Sinkronisasi antar komputer atau server cloud.
- Barcode dan scanner.
- Menambah jadwal kuliah atau kegiatan dari aplikasi. Jadwal dan peminjaman ruangan divalidasi BAAK di luar sistem.
- Kelas pengganti sebagai fitur tersendiri. Kasus ini ditangani dengan sesi manual.
- Pemindahan ATK antar ruangan.
- Pengelolaan UTS/UAS dan distribusi ATK skala besar.
- Penghapusan permanen log.

## 6. Aturan bisnis
1. Setiap aksi tulis dicatat dengan nama petugas yang login dan waktunya.
2. Satu ruangan memiliki satu paket.
3. **Satu ruangan hanya boleh punya satu peminjaman aktif.** Dijaga di `core/` dan oleh unique index di database.
4. Identitas peminjam adalah NPM mahasiswa atau nama dosen. Ini catatan operasional, bukan autentikasi.
5. Peminjam dan pengembali boleh orang yang berbeda.
6. **Pencarian kode ruangan** memakai `kode_cari`: huruf besar, spasi dan tanda hubung dihapus. `a-408`, `A 408`, dan `A408` menuju ruangan yang sama. Data asli tidak diubah. Contoh: `R1101` dengan nama `Arbitrase` tetap disimpan apa adanya.
7. Setiap ruangan wajib punya kode unik. Ruangan baru tidak bisa masuk sistem tanpa kode.
8. **Status ATK**, dihitung backend. Hanya ada empat nilai:
   - **Tersedia:** tidak ada peminjaman aktif dan tidak ada titipan yang belum diterima BAAK.
   - **Dipinjam:** ada peminjaman aktif dan waktu sekarang belum melewati batas.
   - **Belum Kembali:** ada peminjaman aktif dan waktu sekarang sudah melewati batas.
   - **Dititip Security:** ada titipan yang belum diterima BAAK.

   Batas peminjaman adalah jam selesai sesi aktif terakhir pada peminjaman itu.
9. Ambil hanya boleh saat status Tersedia. Status lain menolak ambil dan menampilkan peminjam atau tindakan yang tersedia.
10. Peminjaman ditutup dengan salah satu cara: `kembali`, `titip_security`, `serah_terima`, `koreksi`, atau `hilang`.
11. Pengembalian setelah jam tutup BAAK (22:00) default-nya titip security. Petugas boleh mengubahnya.
12. Titipan tidak bisa dipinjam sampai petugas menekan Diterima BAAK. Waktu kembali dan waktu diterima dicatat terpisah.
13. Pengembalian tanpa pengembali wajib diberi catatan, misalnya "Ditemukan di ruangan".
14. Catatan wajib diisi jika ada item yang tidak dicentang (saat ambil, kembali, serah terima, atau koreksi), atau jika pengembali kosong.
15. **Kelengkapan:** `Lengkap` jika semua item diterima. Selain itu `Tidak Lengkap`. Jika inventaris kosong, tampilkan "Inventaris belum tersedia" dan izinkan catatan tanpa checklist palsu.
16. **Batalkan sesi:** hanya untuk sesi aktif pada peminjaman aktif. Alasan wajib. Sesi tidak dihapus. Statusnya menjadi `dibatalkan`, dan waktu serta petugas dicatat. Batas dihitung ulang. Sesi aktif terakhir tidak bisa dibatalkan. Petugas harus memakai Kembalikan, Serah terima, atau Koreksi.
17. **Tambah sesi:** menambah sesi ke peminjaman aktif yang sama. Tidak membuat peminjaman baru. Ditolak jika waktunya bertabrakan dengan sesi aktif lain pada peminjaman itu. Bisa berupa sesi jadwal atau sesi manual.
18. **Koreksi:** untuk pengembalian yang sudah terjadi tetapi belum ter-scan.
    - Waktu kembali diisi manual. Tidak boleh di masa depan dan tidak boleh sebelum waktu ambil.
    - Alasan wajib.
    - Koreksi tidak bisa dipakai untuk titipan security. Gunakan Kembali biasa.
19. **Tutup sebagai hilang:** dipakai setelah barang dicari di ruangan dan ditanyakan ke peminjam.
    - Item yang tidak dicentang dicatat sebagai hilang.
    - Alasan wajib, minimal 10 karakter.
    - Peminjaman ditutup dengan kelengkapan `Tidak Lengkap`. Kode ruangan kembali Tersedia.
    - Inventaris tidak berubah otomatis ketika peminjaman ditutup sebagai hilang. Petugas dapat mengarsipkan item yang hilang dan menambahkan barang pengganti melalui Pengelolaan.
20. **Serah terima:** hanya untuk status Dipinjam atau Belum Kembali.
    - Peminjaman baru hanya berisi barang yang dicentang.
    - Barang yang tidak dicentang dicatat sebagai tidak kembali pada peminjam lama. Peminjaman lama ditutup dengan kelengkapan `Tidak Lengkap`.
    - Peminjaman lama dan baru dibuat dalam satu transaksi.
21. Peminjaman tertutup dapat dihapus permanen dari UI dengan alasan wajib. Peminjaman aktif dan titipan security yang belum diterima tidak dapat dihapus. Sesi dan checklist ikut dihapus dalam transaksi yang sama; audit trail dilepas dari peminjaman dan tetap disimpan bersama catatan penghapusan.
22. Waktu transaksi dan jadwal memakai WIB. Backend tidak mengandalkan zona waktu mesin.

Konstanta di `config.py`:
- `TOLERANSI_AMBIL_AWAL_MENIT = 60`
- `AMBANG_PILIH_SESI_MENIT = 10`
- `JAM_TUTUP_BAAK = "22:00"`
- `ZONA_WAKTU = "Asia/Jakarta"`

Nilai hanya diubah di `config.py`.

## 7. Aturan penentuan sesi
Input: kode ruangan, tanggal hari ini (WIB), dan jam ambil. Kandidat diambil dari sesi kuliah lebih dulu, lalu kegiatan. Sebuah sesi berlaku pada rentang `mulai <= jam < selesai`.

Terapkan urutan berikut dan berhenti pada aturan pertama yang berlaku.

1. **Cek ambigu lebih dulu.** Jika ada sesi yang akan selesai dalam `AMBANG_PILIH_SESI_MENIT` (10 menit) **dan** sesi berikutnya di ruangan itu mulai dalam `TOLERANSI_AMBIL_AWAL_MENIT` (60 menit), kembalikan `perlu_pilih_sesi: true`. Tidak ada sesi yang dicentang otomatis. Petugas wajib memilih.
2. Jika jam ambil berada di dalam sebuah sesi, pilih sesi itu dengan penanda `pasti`.
3. Jika jam ambil sebelum sesi berikutnya dan selisihnya tidak lebih dari 60 menit, pilih sesi itu dengan penanda `ambil_lebih_awal`.
4. Jika tidak ada yang cocok di sesi kuliah, ulangi langkah 2 dan 3 untuk kegiatan.
5. Jika tetap tidak cocok, petugas membuat sesi manual dengan penanda `tidak_terjadwal`. Keterangan wajib diisi. Jam selesai default `JAM_TUTUP_BAAK`, dan bisa diubah.
6. Jadwal yang bertabrakan di ruangan dan tanggal yang sama ditampilkan sebagai peringatan. Backend mengembalikan `perlu_pilih_sesi: true`, dan petugas wajib memilih sesi yang benar.

Sesi tambahan yang dicentang petugas di luar hasil deteksi diberi penanda `tambahan`.

**Batas Belum Kembali** = jam selesai sesi aktif terakhir pada peminjaman itu.

**Contoh:**
- Ambil pukul 19:58 untuk sesi yang berakhir 20:00, dengan sesi berikutnya mulai 20:00: harus memilih, tidak boleh langsung memilih sesi pertama.
- Ambil pukul 19:45: sesi pertama `pasti`, karena masih lebih dari 10 menit sebelum berakhir.
- Ambil pukul 17:30 untuk kelas 18:00: sesi 18:00 dengan penanda `ambil_lebih_awal`.
- Ambil pukul 16:30 untuk kelas 18:00: lebih dari 60 menit, sehingga `tidak_terjadwal`.

## 8. Alur dan kebutuhan fungsional

### 8.1 Setup, login, dan logout
- Jika belum ada akun, tampilkan form setup. Tidak ada kredensial default.
- Password minimal 8 karakter, disimpan dengan PBKDF2.
- Login menampilkan hasil lewat SweetAlert. Kegagalan menyebut alasan tanpa membocorkan detail internal.
- Logout meminta konfirmasi, lalu menampilkan hasil.
- Cookie HTTP-only `atk_uib_sesi` dengan `SameSite=Lax` menyimpan sesi selama 12 jam. Token dibuat dari `secrets` dan hanya hash SHA-256-nya disimpan.
- Respons 401 di tengah pemakaian mengarahkan ke login dengan pesan "Sesi Anda sudah berakhir".

### 8.2 Ambil ATK
1. Input kode ruangan mendapat fokus awal. Enter mencari.
2. Frontend memanggil `GET /api/ruangan/cari?kode=`. Endpoint ini hanya membaca data.
3. Kode tidak dikenal menampilkan "Kode ruangan tidak ditemukan. Periksa penulisan kode." Tidak ada data yang tersimpan.
4. **Status Dipinjam atau Belum Kembali:** tampilkan panel peminjaman aktif (peminjam, waktu ambil, sesi, batas) dengan tombol **Lihat peminjaman**, **Kembalikan**, dan **Serah terima**. Form ambil tidak tampil.
5. **Status Dititip Security:** tampilkan "Paket ada di security. Tunggu sampai BAAK menerimanya." dengan tautan ke Titipan. Form ambil tidak tampil.
6. **Status Tersedia:**
   - Checklist inventaris, default dicentang. Petugas menghapus centang untuk barang yang tidak dibawa.
   - Daftar sesi hari itu (kuliah dan kegiatan). Sesi yang terdeteksi sudah tercentang. Jika `perlu_pilih_sesi` bernilai true, tidak ada yang tercentang dan petugas wajib memilih.
   - Peringatan bentrok jika ada.
   - Opsi **Tidak terjadwal (sesi manual)**: jam mulai (default jam ambil), jam selesai (default 22:00), dan keterangan wajib.
   - Field peminjam (NPM atau nama, wajib) dan catatan.
7. **Tinjau** menampilkan ringkasan di SweetAlert. Setelah dikonfirmasi, frontend memanggil `POST /api/ambil`.
8. Backend memvalidasi ulang di dalam satu transaksi: status, peminjaman aktif, sesi, dan penanda.
9. Hasil menyebut kode ruangan, peminjam, dan sesi yang tersimpan.

### 8.3 Kembalikan ATK
1. Input kode ruangan. Jika tidak ada peminjaman aktif, tampilkan "Tidak ada peminjaman aktif untuk ruangan ini."
2. Tampilkan peminjam, waktu ambil, sesi aktif, dan petugas yang mencatat ambil.
3. Checklist memakai inventaris yang sama dengan ambil. Default dicentang.
4. Isi kondisi dan pengembali (opsional). Jika pengembali kosong, catatan wajib diisi.
5. Pilih **Kembali biasa** atau **Titip security**. Setelah 22:00, pilihan default-nya titip security.
6. Catatan wajib jika ada item yang tidak diterima.
7. **Tinjau** menampilkan kelengkapan dan status akhir. Setelah dikonfirmasi, frontend memanggil `POST /api/peminjaman/{id}/kembali`.
8. Hasil menyebut `Lengkap`, `Tidak Lengkap`, atau "Menunggu penerimaan BAAK" untuk titipan.

Kelengkapan dihitung backend, bukan di React.

### 8.4 Serah terima
1. Dibuka dari panel peminjaman aktif, dari detail peminjaman, atau dari `/serah-terima?kode=`.
2. Petugas memproses serah terima saat paket benar-benar berpindah dari peminjam lama ke peminjam berikutnya. Sistem tidak memindahkan paket otomatis berdasarkan jadwal atau chat.
3. Data peminjam lama tampil hanya untuk dibaca.
4. Checklist "Barang yang dibawa ke peminjam baru", default dicentang. Barang yang tidak dicentang dicatat sebagai tidak kembali pada peminjam lama.
5. Kondisi (opsional).
6. Peminjam baru (wajib), sesi (sama seperti ambil), dan catatan.
7. Jika ada barang tidak dicentang, tampilkan peringatan: "Barang tidak dicentang dicatat sebagai tidak kembali pada peminjam lama."
8. **Tinjau** menampilkan peminjam lama, barang yang tidak kembali, dan peminjam baru.
9. Setelah dikonfirmasi, frontend memanggil `POST /api/peminjaman/{id}/serah-terima`. Backend menutup peminjaman lama dan membuka peminjaman baru dalam satu transaksi.

### 8.5 Koreksi
1. Dibuka dari detail peminjaman atau dari `/koreksi?kode=`.
2. Waktu kembali sebenarnya (WIB). Validasi: tidak boleh sebelum waktu ambil dan tidak boleh di masa depan.
3. Checklist, kondisi, pengembali (opsional), dan alasan (wajib).
4. Peringatan: "Koreksi tidak bisa dipakai untuk titipan security."
5. **Tinjau**, lalu `POST /api/peminjaman/{id}/koreksi`. Penanda Dikoreksi tercatat.

### 8.6 Tutup sebagai hilang
1. Dibuka dari detail peminjaman atau dari `/hilang?kode=`.
2. Checklist. Barang yang tidak dicentang akan dicatat hilang.
3. Alasan wajib, minimal 10 karakter. Contoh: "Sudah dicari di ruangan dan ditanyakan ke peminjam."
4. Peringatan: "Ruangan akan kembali Tersedia. Inventaris tidak berubah otomatis."
5. **Tinjau**, lalu `POST /api/peminjaman/{id}/hilang`. Penanda Hilang tercatat dan log tetap disimpan.

### 8.7 Detail peminjaman
- Menampilkan peminjam, petugas ambil, waktu ambil, batas Belum Kembali, status, catatan, dan daftar sesi.
- Setiap sesi menampilkan judul, pengampu, kelas peserta, jam, penanda, dan status (aktif atau dibatalkan).
- Tombol aksi: **Kembalikan**, **Serah terima**, **Koreksi**, **Tutup sebagai hilang**.
- **Batalkan sesi:** tombol pada setiap sesi aktif. Alasan wajib (No Class, dosen berhalangan, atau lainnya). Ditolak jika sesi aktif terakhir.
- **Tambah sesi:** pilih sesi jadwal yang belum tercakup, atau isi sesi manual. Ditolak jika bertabrakan.
- Setelah perubahan sesi, hasil menampilkan batas Belum Kembali yang baru.

### 8.8 ATK aktif
- Daftar peminjaman aktif: kode ruangan, peminjam, waktu ambil, sesi berjalan, batas, dan status.
- Setiap baris menuju detail peminjaman.
- Status Belum Kembali diurutkan paling atas.

### 8.9 Titipan security
- Daftar titipan yang belum diterima BAAK: kode ruangan, peminjam terakhir, waktu kembali, dan petugas yang mencatat.
- **Diterima BAAK** memerlukan checkbox "Saya sudah memeriksa paket" dan konfirmasi SweetAlert.
- Setelah tersimpan, status ruangan kembali Tersedia.

### 8.10 Riwayat
- Cari berdasarkan kode ruangan. Menampilkan semua peminjaman, termasuk yang sudah ditutup, terbaru di atas.
- Kolom: peminjam, petugas ambil, waktu ambil, sesi, pengembali, waktu kembali, cara tutup, kelengkapan, penanda, petugas tutup, dan catatan.
- Peminjam terakhir selalu tampil di baris pertama.
- Penanda di riwayat dihitung dari data (cara tutup, kelengkapan, penanda sesi, dan status sesi), bukan disimpan terpisah.

### 8.11 Jadwal (baca saja)
- Pilih tanggal. Jadwal dikelompokkan per ruangan dan diurutkan berdasarkan jam.
- Setiap item menampilkan jenis (kuliah atau kegiatan), judul, pengampu, kelas peserta jika ada, dan jam.
- Bentrok ditampilkan dengan teks "Bentrok", tidak hanya warna.
- Data berasal dari CSV di `data/seed/`.

### 8.12 Laporan CSV
- Pilih rentang tanggal, lalu unduh.
- Kolom: tanggal_ambil, kode_ruangan, peminjam, sesi (dipisah `;`), petugas_ambil, diambil_pada, pengembali, waktu_kembali, cara_tutup, kelengkapan, penanda, petugas_tutup, diterima_baak_pada, dan catatan_tutup.
- Format UTF-8 dengan BOM agar Excel menampilkan karakter Indonesia dengan benar.

### 8.13 Tahap 2
- **Ubah data peminjaman:** ubah peminjam atau catatan dengan alasan wajib. Perubahan dicatat di `audit_log`.
- **Hapus permanen:** transaksi tertutup yang keliru dapat dihapus dari riwayat dengan alasan wajib. Sesi dan checklist ikut dihapus; audit trail tetap tersimpan tanpa relasi ke transaksi yang dihapus.
- **Tandai No Class:** dari jadwal hari ini sebelum ada yang mengambil. Mencegah peringatan palsu.
- **Kelola ruangan dan inventaris:** tambah, ubah, dan hapus item, termasuk mengganti barang yang hilang.
- **Pembaruan CSV:** memperbarui jadwal, kegiatan, ruangan, dan inventaris dari file ke database yang sudah berisi. Penerapan atomik; snapshot sesi di transaksi lama tidak berubah.

### 8.14 Tahap 3 (ringkasan)
- **Simulasi waktu:** disimpan di tabel `pengaturan`. Nonaktif secara default. Saat aktif, topbar menampilkannya dengan jelas.
- **Reset data dummy:** di halaman Pengelolaan. Dialog menyebut data yang dibersihkan, memperingatkan bahwa tindakan ini tidak bisa dibatalkan, dan meminta konfirmasi dua kali. Akun petugas dipertahankan. Seed ditandai nonaktif agar tidak dimuat ulang otomatis.
- Tombol "Muat ulang data demo" terpisah dan hanya tersedia setelah reset.

## 9. Navigasi

| Route | Halaman | Keterangan |
|---|---|---|
| `/login` | Login / setup | Akun pertama dan login |
| `/ambil` | Ambil ATK | Cari ruangan, pilih sesi, simpan |
| `/kembali` | Kembalikan ATK | Checklist, kondisi, kembali atau titip. `?kode=` untuk prefill |
| `/serah-terima` | Serah terima | Peminjam lama ke peminjam baru. `?kode=` untuk prefill |
| `/koreksi` | Koreksi | Pengembalian yang belum ter-scan. `?kode=` untuk prefill |
| `/hilang` | Tutup sebagai hilang | Barang tidak ditemukan. `?kode=` untuk prefill |
| `/peminjaman/:id` | Detail peminjaman | Sesi, tambah dan batalkan sesi, tombol aksi |
| `/aktif` | ATK aktif | Peminjaman yang belum ditutup |
| `/riwayat` | Riwayat | Cari per kode ruangan |
| `/jadwal` | Jadwal | Lihat per tanggal, baca saja |
| `/titipan` | Titipan security | Diterima BAAK |
| `/laporan` | Laporan | Unduh CSV |
| `/pengelolaan` | Pengelolaan | Ruangan, inventaris, dan pembaruan CSV |

**Sidebar utama:** Ambil ATK, Kembalikan ATK, ATK aktif, Riwayat, Jadwal, Titipan security, dan Laporan.
**Menu Tahap 2:** Pengelolaan.

Serah terima, koreksi, dan tutup hilang tidak ada di sidebar. Ketiganya diakses dari detail peminjaman atau dari panel ambil, karena selalu dimulai dari ruangan yang sedang dipinjam.

## 10. Kontrak API

- Semua endpoint berada di bawah `/api`.
- Field JSON memakai `snake_case`.
- Waktu memakai ISO 8601 dengan offset `+07:00`, misalnya `2026-11-26T19:58:00+07:00`.
- Respons sukses berupa JSON data. Respons gagal selalu berbentuk:

```json
{"kode_error": "RUANGAN_SEDANG_DIPINJAM", "pesan": "Ruangan A408 sedang dipinjam oleh 2101234 sejak 18:02. Lakukan kembali atau serah terima terlebih dahulu."}
```

Kontrak lengkap disimpan di `docs/API.md`. Setiap endpoint baru wajib dicatat di sana dan di bagian ini.

### 10.1 Endpoint MVP

| Method | Path | Fungsi | Perlu login |
|---|---|---|---|
| GET | `/api/auth/status` | Cek apakah akun pertama sudah ada | Tidak |
| POST | `/api/auth/setup` | Buat akun petugas pertama | Tidak (hanya jika belum ada akun) |
| POST | `/api/auth/login` | Login dan set cookie | Tidak |
| POST | `/api/auth/logout` | Logout dan hapus sesi | Ya |
| GET | `/api/auth/me` | Data petugas yang login | Ya |
| GET | `/api/ruangan/cari?kode=` | Baca status, inventaris, jadwal hari itu, kandidat sesi, dan peminjaman aktif. Tidak menulis data | Ya |
| POST | `/api/ambil` | Simpan peminjaman baru | Ya |
| PUT | `/api/peminjaman/{id}` | Ubah peminjam/catatan dengan alasan | Ya |
| DELETE | `/api/peminjaman/{id}` | Hapus permanen transaksi tertutup dengan alasan | Ya |
| GET | `/api/peminjaman/aktif` | Daftar peminjaman aktif | Ya |
| GET | `/api/peminjaman/{id}` | Detail peminjaman dan sesinya | Ya |
| POST | `/api/peminjaman/{id}/kembali` | Tutup dengan pengembalian biasa atau titip security | Ya |
| POST | `/api/peminjaman/{id}/serah-terima` | Tutup peminjaman lama dan buka peminjaman baru | Ya |
| POST | `/api/peminjaman/{id}/koreksi` | Tutup dengan waktu kembali manual | Ya |
| POST | `/api/peminjaman/{id}/hilang` | Tutup sebagai hilang | Ya |
| POST | `/api/peminjaman/{id}/tambah-sesi` | Tambah sesi ke peminjaman aktif | Ya |
| POST | `/api/peminjaman/{id}/batalkan-sesi` | Batalkan satu sesi aktif | Ya |
| GET | `/api/titipan` | Daftar titipan yang belum diterima BAAK | Ya |
| POST | `/api/titipan/{id}/diterima-baak` | Konfirmasi titipan diterima BAAK | Ya |
| GET | `/api/riwayat?kode=` | Riwayat per ruangan, terbaru di atas | Ya |
| GET | `/api/jadwal?tanggal=` | Jadwal dan peringatan bentrok | Ya |
| GET | `/api/laporan.csv?mulai=&sampai=` | Unduh CSV | Ya |
| POST | `/api/jadwal/{id}/no-class` | Tandai jadwal hari ini sebelum dipakai transaksi | Ya |
| GET/POST | `/api/pengelolaan/ruangan` | Daftar dan tambah ruangan | Ya |
| PUT/DELETE | `/api/pengelolaan/ruangan/{kode}` | Ubah/pulihkan atau arsipkan ruangan | Ya |
| GET/POST | `/api/pengelolaan/ruangan/{kode}/inventaris` | Daftar dan tambah inventaris | Ya |
| PUT/DELETE | `/api/pengelolaan/ruangan/{kode}/inventaris/{id}` | Ubah/pulihkan atau arsipkan inventaris | Ya |
| POST | `/api/pengelolaan/csv/{jenis}` | Pembaruan atomik data master dari CSV | Ya |

Endpoint Tahap 2 didokumentasikan di `docs/API.md`. Endpoint Tahap 3 belum dibuat dan akan didokumentasikan saat tahap itu diminta.

Untuk Fase 7, daftar aktif mengembalikan sesi aktif, batas Belum Kembali, dan status yang diurutkan agar Belum Kembali tampil dahulu. Penerimaan titipan wajib mengirim `sudah_diperiksa: true`; jadwal harian menandai seluruh sesi yang bentrok di ruangan yang sama; riwayat memuat penanda yang dihitung dari data. Laporan CSV menerima rentang tanggal ambil inklusif dan menghasilkan UTF-8 dengan BOM.

### 10.2 Contoh request dan respons

`GET /api/auth/status` menghasilkan `{"perlu_setup": true}` sebelum setup, lalu `false`. Setup menerima username 3–50 karakter, nama 1–100 karakter, dan password 8–256 karakter. `POST /api/auth/setup` membuat akun pertama tanpa membuat sesi login. Login sukses mengembalikan objek `petugas` (`id`, `username`, `nama`) serta cookie sesi HTTP-only. `GET /api/auth/me` mengembalikan identitas petugas tanpa password. Logout menghapus sesi dan cookie.

**Cari ruangan** (`GET /api/ruangan/cari?kode=A408`):

```json
{
  "kode_ruangan": "A408",
  "gedung": "A",
  "jenis": "Ruangan Biasa",
  "jenis_ac": "AC Aqua YV",
  "perangkat_tayang": "Infocus Epson X300",
  "status": "Tersedia",
  "inventaris": [{"id": 1, "nama": "Remote AC", "jumlah": 1}, {"id": 2, "nama": "Spidol", "jumlah": 2}],
  "jadwal_hari_ini": [
    {"id": 12, "jenis": "kuliah", "judul": "Desain Interaksi", "pengampu": "Genta", "kelas_peserta": "1SIMD", "mulai": "2026-11-26T18:00:00+07:00", "selesai": "2026-11-26T20:00:00+07:00"},
    {"id": 13, "jenis": "kuliah", "judul": "Arsikom", "pengampu": "Jaslina", "kelas_peserta": "1SIMD", "mulai": "2026-11-26T20:00:00+07:00", "selesai": "2026-11-26T22:00:00+07:00"}
  ],
  "kandidat_sesi": [{"jadwal_id": 12, "penanda": "pasti"}],
  "waktu_sekarang": "2026-11-26T17:30:00+07:00",
  "sesi_manual_default": {"mulai": "2026-11-26T17:30:00+07:00", "selesai": "2026-11-26T22:00:00+07:00"},
  "perlu_pilih_sesi": false,
  "peminjaman_aktif": null
}
```

Jika status Dipinjam atau Belum Kembali, `peminjaman_aktif` berisi `id`, `peminjam`, `diambil_pada`, `batas_belum_kembali`, dan daftar sesi aktif.

**Ambil** (`POST /api/ambil`):

```json
{
  "kode_ruangan": "A408",
  "peminjam": "2101234",
  "catatan": "",
  "item_dibawa": [1, 2],
  "jadwal_ids": [12, 13],
  "sesi_manual": null
}
```

Untuk sesi manual, isi `sesi_manual` dengan `{"mulai": "...", "selesai": "...", "keterangan": "Kelas pengganti dosen X"}` dan kosongkan `jadwal_ids`.

Ambil sukses berstatus `201` dan mengembalikan `peminjaman_id`, `kode_ruangan`, `peminjam`, serta sesi yang disimpan dan penandanya. Jika jadwal perlu dipilih petugas, backend mengembalikan `409 PERLU_PILIH_SESI`. Kode ruangan yang tidak dikenal menghasilkan `404 RUANGAN_TIDAK_DITEMUKAN` tanpa menyimpan transaksi.

**Kembali** (`POST /api/peminjaman/{id}/kembali`):

```json
{"item_diterima": [1, 2], "pengembali": "", "kondisi": "", "cara": "titip_security", "catatan": "Ditemukan di ruangan"}
```

`cara` berisi `kembali` atau `titip_security`.

**Serah terima** (`POST /api/peminjaman/{id}/serah-terima`):

```json
{"peminjam_baru": "Nama Dosen", "item_dibawa": [1, 2], "jadwal_ids": [13], "sesi_manual": null, "kondisi": "", "catatan": ""}
```

**Koreksi** (`POST /api/peminjaman/{id}/koreksi`):

```json
{"waktu_kembali": "2026-11-26T21:00:00+07:00", "item_diterima": [1, 2], "pengembali": "", "kondisi": "", "alasan": "Lupa mencatat, dikembalikan pukul 21:00"}
```

**Tutup hilang** (`POST /api/peminjaman/{id}/hilang`):

```json
{"item_diterima": [1], "alasan": "Sudah dicari di ruangan dan ditanyakan ke peminjam"}
```

**Tambah sesi** (`POST /api/peminjaman/{id}/tambah-sesi`): `{"jadwal_id": 13}` atau `{"sesi_manual": {"mulai": "...", "selesai": "...", "keterangan": "..."}}`

**Batalkan sesi** (`POST /api/peminjaman/{id}/batalkan-sesi`): `{"peminjaman_sesi_id": 5, "alasan": "No Class, dosen berhalangan"}`

`GET /api/peminjaman/{id}` mengembalikan detail peminjaman, petugas, inventaris beserta checklist, semua sesi, status ATK, dan batas Belum Kembali. Endpoint aksi penutupan mengembalikan kelengkapan; serah terima juga mengembalikan ID peminjaman baru. Respons pencarian ruangan memuat `cara_kembali_default` dari waktu server WIB; default menjadi `titip_security` mulai pukul 22:00.

Nilai `penanda` pada sesi: `pasti`, `ambil_lebih_awal`, `tambahan`, `tidak_terjadwal`.

### 10.3 Kode error

| kode_error | HTTP | Arti |
|---|---|---|
| `VALIDASI_GAGAL` | 422 | Input tidak sesuai aturan, misalnya catatan wajib kosong |
| `WAKTU_TIDAK_VALID` | 422 | Waktu koreksi di masa depan atau sebelum waktu ambil |
| `TIDAK_LOGIN` | 401 | Belum login atau sesi sudah berakhir |
| `LOGIN_GAGAL` | 401 | Username atau password salah |
| `AKUN_SUDAH_ADA` | 409 | Setup sudah pernah dilakukan |
| `RUANGAN_TIDAK_DITEMUKAN` | 404 | Kode ruangan tidak terdaftar |
| `PEMINJAMAN_TIDAK_DITEMUKAN` | 404 | ID peminjaman tidak ada |
| `RUANGAN_SEDANG_DIPINJAM` | 409 | Ambil ditolak karena ada peminjaman aktif. Respons menyertakan data peminjam |
| `RUANGAN_DITITIP_SECURITY` | 409 | Ambil ditolak karena titipan belum diterima BAAK |
| `TIDAK_ADA_PEMINJAMAN_AKTIF` | 409 | Kembali, serah terima, koreksi, atau hilang tanpa peminjaman aktif |
| `PERLU_PILIH_SESI` | 409 | Ambil ambigu atau bentrok. Petugas harus memilih sesi |
| `SESI_BENTROK` | 409 | Tambah sesi bertabrakan dengan sesi aktif lain |
| `SESI_TERAKHIR_AKTIF` | 409 | Batalkan sesi ditolak karena ini sesi aktif terakhir |
| `STATUS_TIDAK_SESUAI` | 409 | Aksi tidak berlaku untuk status saat ini |
| `INTERNAL_ERROR` | 500 | Kesalahan tak terduga. Detail tidak ditampilkan |

## 11. Data dan arsitektur

- **Frontend:** React + Vite, React Router, SweetAlert2.
- **Backend:** FastAPI dengan Pydantic. Route berada di `backend/routes/`.
- **Aturan domain:** `core/`, Python murni tanpa FastAPI atau SQL.
- **Akses data:** SQLite lewat `db/database.py` dan `db/repository.py`.

### 11.1 Tabel

| Tabel | Isi utama |
|---|---|
| `petugas` | id, username (unik), nama, password_hash, dibuat_pada |
| `sesi_login` | id, petugas_id, token_hash (unik), kedaluwarsa_pada |
| `ruangan` | kode_cari (primary key), kode_ruangan (teks asli), nama, gedung, jenis, kapasitas, jenis_ac, perangkat_tayang, aktif (arsip lunak) |
| `item_inventaris` | id, kode_cari, nama, jumlah, aktif (arsip lunak) |
| `jadwal` | id, kode_cari, jenis (`kuliah` atau `kegiatan`), judul, pengampu, kelas_peserta (boleh kosong), mulai, selesai, no_class, aktif |
| `peminjaman` | id, kode_cari, peminjam, catatan_ambil, diambil_pada, petugas_ambil_id, diserahkan_dari_id (boleh kosong), aktif (0 atau 1), waktu_kembali, dicatat_tutup_pada, petugas_tutup_id, cara_tutup, pengembali, kondisi, kelengkapan, catatan_tutup, diterima_baak_pada, diterima_baak_oleh_id, input_susulan, dihapus_pada, dihapus_oleh, alasan_hapus |
| `peminjaman_sesi` | id, peminjaman_id, jadwal_id (boleh kosong), judul, pengampu, kelas_peserta, mulai, selesai, penanda, status (`aktif` atau `dibatalkan`), alasan_batal, dibatalkan_pada, dibatalkan_oleh_id |
| `item_checklist` | peminjaman_id, item_id, tahap (`ambil` atau `tutup`), dicentang |
| `audit_log` | id, waktu, petugas_id, aksi, peminjaman_id, detail |

Tahap 2 menambahkan kolom arsip lunak dan No Class. Kolom `input_susulan` dan kolom `dihapus_*` dipertahankan untuk kompatibilitas data lama; fitur input susulan telah dihapus dan transaksi baru tidak lagi memakai hapus lunak. Tahap 3 menambah `pengaturan`.

**Catatan desain:** `peminjaman_sesi` menyalin judul, pengampu, kelas peserta, mulai, dan selesai saat sesi dicakup. Dengan begitu, perubahan jadwal di kemudian hari tidak mengubah riwayat.

### 11.2 Aturan database
- **Satu peminjaman aktif per ruangan**, dijaga dengan unique index parsial:
  ```sql
  CREATE UNIQUE INDEX satu_peminjaman_aktif_per_ruangan
    ON peminjaman(kode_cari) WHERE aktif = 1;
  ```
- **Titipan** dikenali dari `cara_tutup = 'titip_security'` dan `diterima_baak_pada IS NULL`.
- Ambil, kembali, serah terima, koreksi, hilang, tambah sesi, batalkan sesi, dan Diterima BAAK berjalan dalam transaksi `BEGIN IMMEDIATE`. Kegagalan di tengah tidak boleh menyisakan data setengah tersimpan.
- Kode ruangan dicari lewat `kode_cari`. Kode asli tetap tersimpan di `kode_ruangan`.

### 11.3 Data awal (seed)
- File: `data/seed/ruangan.csv`, `item_inventaris.csv`, `jadwal_kuliah.csv`, `kegiatan.csv`.
- Dimuat hanya jika tabel `ruangan` kosong.
- Gedung dan lantai hanya untuk tampilan. Tidak dipakai untuk parsing kode.
- Contoh data demo:
  - **A408:** Desain Interaksi (Genta, kelas 1SIMD) pukul 18:00–20:00, lalu Arsikom (Jaslina, kelas 1SIMD) pukul 20:00–22:00.
  - **A410:** satu sesi kuliah. Inventaris AC Aqua YV dan Infocus Epson X300.
  - **R1001:** AC Daikin dan Smart TV, tanpa proyektor.
  - **B316:** kegiatan organisasi dari `kegiatan.csv`.

### 11.4 Struktur folder

```text
atk_uib_react/
├── backend/
│   ├── main.py
│   ├── deps.py
│   ├── schemas.py
│   └── routes/          auth.py, ruangan.py, peminjaman.py, titipan.py, jadwal.py, laporan.py
├── core/
├── db/                  schema.sql, database.py, repository.py
├── data/seed/
├── tests/
├── docs/API.md
├── config.py
├── requirements.txt
├── README.md
└── frontend/
    ├── package.json
    ├── vite.config.js
    ├── public/          logo-uib.png
    └── src/
        ├── api.js
        ├── App.jsx
        ├── styles.css
        ├── pages/
        └── components/
```

### 11.5 Build produksi
FastAPI menyajikan `frontend/dist`. Path non-`/api` yang bukan file statis dikembalikan ke `index.html`, sehingga refresh di halaman mana pun tidak menghasilkan 404.

## 12. Feedback dan error
- Setiap aksi yang menyimpan, mengubah, menerima, login, logout, atau mengekspor memberi hasil yang jelas.
- Aksi berisiko (ambil, kembali, serah terima, koreksi, tutup hilang, batalkan sesi, Diterima BAAK, logout, hapus permanen, reset) meminta konfirmasi sebelum eksekusi.
- Pesan gagal menyebut alasan yang bisa dipahami. Contoh: "Ruangan A408 sedang dipinjam oleh 2101234 sejak 18:02. Lakukan kembali atau serah terima terlebih dahulu."
- Error jaringan menampilkan "Tidak dapat terhubung ke server lokal. Pastikan backend berjalan."
- Hasil SweetAlert tidak hilang otomatis.
- Tombol simpan dinonaktifkan selama request berjalan.

## 13. Nonfungsional
- Responsif untuk desktop dan ponsel.
- Label form terhubung dengan input. Fokus keyboard terlihat. Status tidak hanya dibedakan lewat warna.
- Tidak memakai CDN atau font eksternal.
- Traceback, hash password, dan detail internal tidak pernah ditampilkan.
- Tanggal dan ekspor memakai WIB.
- Perubahan database bersifat transaksional.
- Tes tidak menyentuh database nyata.

## 14. Skenario penerimaan
1. Setup akun, login, logout, lalu login lagi.
2. Kode A408 yang valid menampilkan inventaris dan dua sesi hari itu.
3. Kode yang tidak dikenal memberi pesan dan tidak menyimpan apa pun.
4. Kelas satu sesi (A410 saat jam kuliah): sesi, mata kuliah, dan dosen muncul otomatis.
5. Dua sesi berurutan (A408): ambil pukul 17:30 diberi `ambil_lebih_awal`. Centang sesi 1 dan sesi 2. Kedua sesi tercatat dengan dosen masing-masing. Kembali setelah 22:00 berstatus titip security.
6. Ambil pukul 19:58 untuk pergantian 20:00: petugas wajib memilih sesi. Tidak ada yang tercentang otomatis.
7. Batalkan sesi 2 (No Class): batas Belum Kembali menjadi 20:00. Pembatalan sesi aktif terakhir ditolak.
8. Kegiatan (B316 saat jam kegiatan): kegiatan dan pengampu muncul dari jadwal.
9. Ruangan tanpa jadwal: sesi manual dengan penanda `tidak_terjadwal`, keterangan wajib, dan jam selesai yang bisa diubah.
10. Ambil lebih dari 60 menit sebelum sesi: `tidak_terjadwal`.
11. Ruangan yang masih dipinjam menolak ambil dan menampilkan nama peminjam. Dua ambil bersamaan untuk ruangan yang sama: hanya satu yang berhasil.
12. Hanya remote yang dibawa: catatan wajib, item lain tidak tercentang, status Dipinjam.
13. Serah terima: peminjaman lama berstatus `Tidak Lengkap` jika ada barang tidak dicentang. Peminjaman baru hanya berisi barang yang dibawa. Keduanya dalam satu transaksi.
14. Tambah sesi menambah sesi ke peminjaman aktif, bukan membuat peminjaman baru. Sesi yang bertabrakan ditolak.
15. Koreksi: waktu kembali manual tercatat dengan penanda Dikoreksi. Waktu di masa depan ditolak. Koreksi tidak bisa dipakai untuk titip security.
16. Tutup sebagai hilang: ruangan kembali Tersedia, peminjaman ditutup `Tidak Lengkap`, penanda Hilang tercatat, dan log tetap ada.
17. Peminjaman yang sudah lewat batas tampil sebagai Belum Kembali di paling atas ATK aktif.
18. Titip security berstatus Dititip Security. Ruangan tidak bisa dipinjam sampai Diterima BAAK, lalu kembali Tersedia.
19. Riwayat A408 menampilkan peminjam terakhir di atas, lengkap dengan penanda.
20. Jadwal bentrok dari data awal tampil sebagai peringatan.
21. Pengembalian tanpa pengembali wajib diberi catatan.
22. CSV terbuka di Excel dengan karakter Indonesia yang benar.
23. Refresh di halaman mana pun tidak menghasilkan 404.
24. Tes `core/`, `db/`, dan API lulus.

## 15. Asumsi dan keputusan terbuka
- Jadwal dan kegiatan berasal dari CSV sampai akses Akademik tersedia. Format asli belum ditentukan.
- Semua petugas yang login memiliki akses yang sama, termasuk untuk batalkan dan tambah sesi.
- **Barang hilang tidak mengubah inventaris secara otomatis.** Petugas mengarsipkan barang yang hilang dan menambahkan barang pengganti di Pengelolaan.
- Penambahan dan pembaruan ruangan, inventaris, jadwal, atau kegiatan dapat dilakukan dari Pengelolaan menggunakan form atau CSV seed.
- Frontend belum memiliki tes otomatis. Menambah Vitest memerlukan persetujuan dan dicatat sebagai keterbatasan.
- Mekanisme seed nonaktif pada reset (Tahap 3) ditentukan saat implementasi dan harus diuji sebelum fitur ditandai selesai.
- Logo UIB dipakai dari aset lokal. Tidak ada aset yang diambil dari internet.
