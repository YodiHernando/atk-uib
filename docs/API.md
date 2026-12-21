# Kontrak API ATK UIB

Kontrak ini mencakup endpoint MVP dari PRD bagian 10.1. Semua path berawalan `/api`, JSON memakai `snake_case`, dan waktu memakai ISO 8601 dengan offset WIB (`+07:00`). Kecuali tiga endpoint autentikasi publik di bawah, semua endpoint memerlukan cookie sesi login yang valid.

## Format respons dan autentikasi

- Sukses mengembalikan JSON, kecuali unduhan laporan CSV.
- Kegagalan selalu berbentuk `{"kode_error":"...","pesan":"..."}` dengan status HTTP yang sesuai.
- Cookie `atk_uib_sesi` bersifat HTTP-only, `SameSite=Lax`, dan berlaku 12 jam. Token sesi mentah tidak dikirim dalam JSON; database hanya menyimpan SHA-256 token.
- `GET /api/auth/status`, `POST /api/auth/setup`, dan `POST /api/auth/login` tidak memerlukan login. `POST /api/auth/setup` hanya berhasil sebelum akun petugas pertama dibuat.

## Endpoint MVP

| Method dan path | Login | Fungsi |
|---|---:|---|
| `GET /api/auth/status` | Tidak | Mengembalikan apakah akun petugas sudah dibuat. |
| `POST /api/auth/setup` | Tidak | Membuat akun pertama; password minimal 8 karakter. |
| `POST /api/auth/login` | Tidak | Memeriksa username/password dan membuat cookie sesi. |
| `POST /api/auth/logout` | Ya | Menghapus sesi aktif dan cookie. |
| `GET /api/auth/me` | Ya | Mengembalikan identitas petugas yang login. |
| `GET /api/ruangan/cari?kode=` | Ya | Mengembalikan ruang, status, inventaris, jadwal hari ini, kandidat sesi, serta peminjaman aktif bila ada. Tidak menulis data. |
| `POST /api/ambil` | Ya | Membuka peminjaman baru dan mencatat item serta sesi. |
| `GET /api/peminjaman/aktif` | Ya | Daftar peminjaman aktif, Belum Kembali diurutkan lebih dulu. |
| `PUT /api/peminjaman/{id}` | Ya | Mengubah peminjam/catatan dengan alasan dan audit log. |
| `DELETE /api/peminjaman/{id}` | Ya | Menghapus permanen transaksi tertutup dengan alasan; audit trail tetap dicatat. |
| `GET /api/peminjaman/{id}` | Ya | Detail peminjaman dan sesi yang dicakup. |
| `POST /api/peminjaman/{id}/kembali` | Ya | Menutup sebagai kembali biasa atau titip security. |
| `POST /api/peminjaman/{id}/serah-terima` | Ya | Menutup peminjaman lama dan membuka peminjaman baru secara atomik. |
| `POST /api/peminjaman/{id}/koreksi` | Ya | Mencatat pengembalian yang sudah terjadi dengan waktu manual. |
| `POST /api/peminjaman/{id}/hilang` | Ya | Menutup peminjaman sebagai hilang. |
| `POST /api/peminjaman/{id}/tambah-sesi` | Ya | Menambahkan sesi ke peminjaman aktif. |
| `POST /api/peminjaman/{id}/batalkan-sesi` | Ya | Membatalkan sesi aktif dengan alasan. |
| `GET /api/titipan` | Ya | Daftar titipan yang belum diterima BAAK. |
| `POST /api/titipan/{id}/diterima-baak` | Ya | Mencatat penerimaan paket oleh BAAK. |
| `GET /api/riwayat?kode=` | Ya | Riwayat ruangan, terbaru lebih dulu. |
| `GET /api/jadwal?tanggal=` | Ya | Jadwal per tanggal dan peringatan bentrok. Baca saja. |
| `GET /api/laporan.csv?mulai=&sampai=` | Ya | Mengunduh laporan CSV UTF-8 dengan BOM. |
| `POST /api/jadwal/{id}/no-class` | Ya | Menandai jadwal hari ini No Class sebelum sesi dicakup. |
| `GET /api/pengelolaan/ruangan` | Ya | Daftar ruangan aktif dan arsip. |
| `POST /api/pengelolaan/ruangan` | Ya | Menambahkan ruangan. |
| `PUT /api/pengelolaan/ruangan/{kode}` | Ya | Mengubah atau memulihkan data ruangan. |
| `DELETE /api/pengelolaan/ruangan/{kode}` | Ya | Mengarsipkan ruangan tanpa menghapus histori. |
| `GET /api/pengelolaan/ruangan/{kode}/inventaris` | Ya | Daftar inventaris aktif dan arsip. |
| `POST`, `PUT`, `DELETE /api/pengelolaan/ruangan/{kode}/inventaris[/{id}]` | Ya | Tambah, ubah/pulihkan, atau arsipkan inventaris. |
| `POST /api/pengelolaan/csv/{jenis}` | Ya | Memperbarui data master dari CSV secara atomik. Jenis: `ruangan`, `inventaris`, `jadwal_kuliah`, `kegiatan`. |

## Request tulis

### Setup dan login

`POST /api/auth/setup`:

```json
{"username":"petugas","nama":"Nama Petugas","password":"minimal-8-karakter"}
```

Username 3–50 karakter, nama 1–100 karakter, dan password 8–256 karakter. Respons setup `201` berisi `{"petugas":{"id":1,"username":"petugas","nama":"Nama Petugas"}}`; setup tidak otomatis membuat sesi login.

`POST /api/auth/login`:

```json
{"username":"petugas","password":"kata-sandi"}
```

`GET /api/auth/status` menghasilkan `{"perlu_setup":true}` sebelum akun pertama dibuat dan `false` setelahnya. Login sukses menghasilkan identitas petugas di bawah `petugas` dan mengatur cookie sesi. `GET /api/auth/me` menghasilkan `{"id":1,"username":"petugas","nama":"Nama Petugas"}`. Logout sukses menghasilkan `{"pesan":"Logout berhasil."}` dan menghapus cookie.

### Ambil ATK

`POST /api/ambil`:

```json
{
  "kode_ruangan":"A408",
  "peminjam":"2101234",
  "catatan":"",
  "item_dibawa":[1,2],
  "jadwal_ids":[12,13],
  "sesi_manual":null
}
```

`kode_ruangan` wajib 1–40 karakter, `peminjam` 1–120 karakter, dan `catatan` paling banyak 500 karakter. `item_dibawa` berisi ID inventaris yang dibawa. `jadwal_ids` berisi sesi yang dipilih dari jadwal hari ini; penanda dihitung oleh backend dan tidak dikirim oleh klien.

Untuk sesi manual, kirim `jadwal_ids: []` dan isi `sesi_manual` dengan:

```json
{"mulai":"2026-11-26T19:58:00+07:00","selesai":"2026-11-26T22:00:00+07:00","keterangan":"Kelas pengganti"}
```

Backend menentukan penanda sesi dan memvalidasi ulang status ruangan, sesi, serta item di dalam transaksi.

Ambil sukses mengembalikan HTTP `201` dengan `peminjaman_id`, kode ruangan asli, peminjam, dan sesi tersimpan beserta penandanya. Jika jadwal ambigu atau bentrok dan petugas belum memilih, respons `409` memakai `PERLU_PILIH_SESI`. Kode ruangan tidak dikenal menghasilkan `404` dan tidak menyimpan data.

### Kembali dan penutupan

`POST /api/peminjaman/{id}/kembali`:

```json
{"item_diterima":[1,2],"pengembali":"","kondisi":"","cara":"titip_security","catatan":"Ditemukan di ruangan"}
```

`cara` adalah `kembali` atau `titip_security`.

`POST /api/peminjaman/{id}/serah-terima`:

```json
{"peminjam_baru":"Nama Dosen","item_dibawa":[1,2],"jadwal_ids":[13],"sesi_manual":null,"kondisi":"","catatan":""}
```

`POST /api/peminjaman/{id}/koreksi`:

```json
{"waktu_kembali":"2026-11-26T21:00:00+07:00","item_diterima":[1,2],"pengembali":"","kondisi":"","alasan":"Lupa mencatat pengembalian"}
```

Waktu koreksi tidak boleh sebelum waktu ambil atau di masa depan. Koreksi tidak berlaku untuk titipan security.

`POST /api/peminjaman/{id}/hilang`:

```json
{"item_diterima":[1],"alasan":"Sudah dicari di ruangan dan ditanyakan ke peminjam"}
```

Alasan minimal 10 karakter. Item yang tidak diterima dicatat sebagai hilang; inventaris tidak diubah otomatis.

### Pengelolaan sesi dan titipan

`POST /api/peminjaman/{id}/tambah-sesi` menerima salah satu bentuk berikut:

```json
{"jadwal_id":13}
```

atau:

```json
{"sesi_manual":{"mulai":"2026-11-26T20:00:00+07:00","selesai":"2026-11-26T22:00:00+07:00","keterangan":"Kelas pengganti"}}
```

`POST /api/peminjaman/{id}/batalkan-sesi`:

```json
{"peminjaman_sesi_id":5,"alasan":"No Class, dosen berhalangan"}
```

`GET /api/peminjaman/{id}` mengembalikan semua kolom operasional peminjaman, detail ruangan, petugas ambil/tutup, daftar sesi (termasuk yang dibatalkan), inventaris beserta checklist ambil/tutup, `status`, dan `batas_belum_kembali` (`null` jika sudah ditutup).

Respons aksi penutupan menyertakan `peminjaman_id` dan `kelengkapan`. Kembali juga menyertakan `cara` dan `menunggu_penerimaan_baak`. Serah terima berstatus `201` dan menyertakan `peminjaman_lama_id` serta `peminjaman_baru_id`. Koreksi menyertakan `waktu_kembali` dan penanda `Dikoreksi`; tutup hilang menyertakan status ruangan `Tersedia` dan penanda `Hilang`.

Tambah sesi berstatus `201` dan mengembalikan `peminjaman_sesi_id` serta batas baru. Batalkan sesi mengembalikan batas baru. Keduanya hanya berlaku pada peminjaman aktif.

`POST /api/titipan/{id}/diterima-baak` mencatat konfirmasi penerimaan. Alur UI meminta petugas memastikan paket sudah diperiksa sebelum request dikirim.

`GET /api/peminjaman/aktif` menghasilkan `{"peminjaman":[...],"jumlah":n}`. Setiap baris memuat `id`, kode dan nama ruangan, peminjam, petugas ambil, `diambil_pada`, sesi aktif, `batas_belum_kembali`, serta `status`. Status Belum Kembali berada di urutan pertama.

`GET /api/titipan` menghasilkan `{"titipan":[...],"jumlah":n}` untuk paket yang menunggu penerimaan. Untuk menerima, `POST /api/titipan/{id}/diterima-baak` harus mengirim `{"sudah_diperiksa":true}`. Nilai `false` ditolak; titipan yang sudah diproses tidak dapat diterima lagi.

`GET /api/riwayat?kode=A408` menghasilkan kode/nama ruangan, `peminjam_terakhir`, `jumlah`, dan daftar `peminjaman` terbaru dahulu. Setiap transaksi memuat data penutupan, sesi (termasuk sesi batal), petugas, kelengkapan, dan `penanda` turunan.

`GET /api/jadwal?tanggal=2026-11-29` (tanggal opsional, default tanggal WIB hari ini) menghasilkan `tanggal`, `jumlah`, dan daftar jadwal terurut ruangan lalu waktu. Tiap item memiliki boolean `bentrok`; setiap sesi yang bertumpang-tindih ditandai.

`POST /api/jadwal/{id}/no-class` hanya berlaku pada jadwal aktif hari ini yang belum dipakai oleh transaksi. Sesi bertanda No Class tidak ditawarkan pada pencarian ruangan dan tidak ikut peringatan bentrok.

`GET /api/laporan.csv?mulai=2026-11-01&sampai=2026-11-29` mengunduh transaksi berdasarkan tanggal ambil (inklusif), dengan header berurutan seperti daftar kolom CSV di bawah. Rentang terbalik ditolak dengan HTTP 422.

`PUT /api/peminjaman/{id}` menerima `peminjam` dan/atau `catatan_ambil` serta `alasan` wajib. Perubahan ditulis ke audit log. `DELETE /api/peminjaman/{id}` menerima `{"alasan":"..."}`. Hanya transaksi tertutup yang dapat dihapus permanen; transaksi aktif dan titipan security yang belum diterima ditolak. Sesi dan checklist transaksi ikut dihapus dalam satu transaksi database. Event audit lama dipertahankan tanpa relasi dan detail transaksi yang dihapus disamarkan; event penghapusan menyimpan ID dan alasan. Penghapusan berhasil membuat transaksi tidak lagi muncul di riwayat atau laporan.

Permintaan administrasi ruangan menggunakan `kode_ruangan`, `nama`, `gedung`, `jenis`, `kapasitas`, `jenis_ac`, dan `perangkat_tayang`. Inventaris memakai `nama` dan `jumlah`. Delete mengarsipkan; PUT mengubah atau memulihkan. Perubahan inventaris ditolak selama paket dipinjam agar checklist peminjaman aktif tidak berubah di tengah transaksi.

Pembaruan CSV mengirim JSON `{"nama_file":"jadwal_kuliah.csv","isi":"...konten CSV..."}`. Nama file harus cocok dengan jenis endpoint. Header mengikuti file seed. Seluruh isi divalidasi sebelum transaksi commit; entri ruangan dan inventaris di-upsert (baris yang tidak dikirim tetap), sedangkan jadwal dari jenis file terkait yang tidak lagi ada diarsipkan. Penanda No Class dipertahankan pada jadwal yang sama; snapshot sesi pada peminjaman tetap utuh.

## Pencarian ruangan

`GET /api/ruangan/cari?kode=A408` mengembalikan `kode_ruangan`, data ruang, status, `inventaris`, `jadwal_hari_ini`, `kandidat_sesi`, `perlu_pilih_sesi`, dan `peminjaman_aktif` (null bila tidak ada). Respons juga berisi `waktu_sekarang`, `sesi_manual_default` (`mulai`, `selesai`), dan `cara_kembali_default` dalam WIB supaya form tidak memakai jam mesin klien untuk default bisnis. Kandidat membawa `jadwal_id` serta `penanda`. Jika peminjaman aktif ada, ringkasannya memuat `id`, `peminjam`, `diambil_pada`, `batas_belum_kembali`, dan sesi aktif.

Contoh sukses:

```json
{
  "kode_ruangan":"A408",
  "gedung":"A",
  "jenis":"Ruangan Biasa",
  "jenis_ac":"AC Aqua YV",
  "perangkat_tayang":"Infocus Epson X300",
  "status":"Tersedia",
  "inventaris":[{"id":1,"nama":"Remote AC","jumlah":1}],
  "jadwal_hari_ini":[],
  "kandidat_sesi":[],
  "perlu_pilih_sesi":false,
  "peminjaman_aktif":null
}
```

Kode pencarian dinormalisasi menjadi huruf besar tanpa spasi dan tanda hubung; kode asli tetap disimpan. Status hanya `Tersedia`, `Dipinjam`, `Belum Kembali`, atau `Dititip Security`.

## Error

| `kode_error` | HTTP | Kondisi |
|---|---:|---|
| `VALIDASI_GAGAL` | 422 | Input tidak memenuhi aturan atau catatan wajib kosong. |
| `DATA_SUDAH_ADA` | 409 | Kode ruangan atau nama inventaris sudah digunakan. |
| `WAKTU_TIDAK_VALID` | 422 | Waktu koreksi sebelum ambil atau di masa depan. |
| `TIDAK_LOGIN` | 401 | Cookie tidak valid atau sesi berakhir. |
| `LOGIN_GAGAL` | 401 | Username atau password salah. |
| `AKUN_SUDAH_ADA` | 409 | Setup pertama sudah dilakukan. |
| `RUANGAN_TIDAK_DITEMUKAN` | 404 | Kode ruangan tidak terdaftar. |
| `PEMINJAMAN_TIDAK_DITEMUKAN` | 404 | ID peminjaman tidak ada. |
| `RUANGAN_SEDANG_DIPINJAM` | 409 | Ada peminjaman aktif; respons menyertakan peminjam. |
| `RUANGAN_DITITIP_SECURITY` | 409 | Titipan belum diterima BAAK. |
| `TIDAK_ADA_PEMINJAMAN_AKTIF` | 409 | Aksi memerlukan peminjaman aktif. |
| `PERLU_PILIH_SESI` | 409 | Sesi ambigu atau jadwal bentrok; petugas harus memilih. |
| `SESI_BENTROK` | 409 | Sesi baru bertabrakan dengan sesi aktif. |
| `SESI_TERAKHIR_AKTIF` | 409 | Sesi aktif terakhir tidak dapat dibatalkan. |
| `STATUS_TIDAK_SESUAI` | 409 | Aksi tidak berlaku untuk status saat ini. |
| `TIDAK_DITEMUKAN` | 404 | Path endpoint tidak terdaftar. |
| `METODE_TIDAK_DIDUKUNG` | 405 | Metode HTTP tidak didukung untuk endpoint tersebut. |
| `INTERNAL_ERROR` | 500 | Kesalahan tak terduga tanpa detail internal. |

## CSV laporan

Kolom berurutan: `tanggal_ambil`, `kode_ruangan`, `peminjam`, `sesi`, `petugas_ambil`, `diambil_pada`, `pengembali`, `waktu_kembali`, `cara_tutup`, `kelengkapan`, `penanda`, `petugas_tutup`, `diterima_baak_pada`, `catatan_tutup`. Sesi jamak dipisahkan dengan `;`. File memakai UTF-8 BOM agar karakter Indonesia terbaca benar di Excel.

## Tahap 3 (belum dikerjakan)

Mode simulasi waktu dan reset data dummy belum termasuk kontrak ini. Tambahkan saat Tahap 3 dimulai, bersama pembaruan PRD bagian 10.
