# ATK UIB

Aplikasi lokal untuk petugas BAAK mencatat peminjaman, pengembalian, titipan security, riwayat, jadwal, dan laporan paket ATK per ruangan. Aturan bisnis, autentikasi, waktu, serta akses SQLite dijalankan oleh Python/FastAPI. React hanya menampilkan data dan mengirim input.

## Kebutuhan

- Python 3.11 atau lebih baru
- Node.js yang mendukung Vite 8
- Windows dengan PowerShell (contoh perintah di bawah)

## Persiapan pertama

Dari folder proyek:

```powershell
python -m pip install -r requirements.txt
cd frontend
npm.cmd install
npm.cmd run build
cd ..
```

Build diperlukan agar FastAPI dapat menyajikan aplikasi melalui satu alamat lokal.

## Menjalankan aplikasi

Dari folder proyek:

```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Buka <http://127.0.0.1:8000>. Pada penggunaan pertama, buat akun petugas BAAK. Setelah login, sidebar menyediakan Ambil ATK, Kembalikan ATK, ATK aktif, Riwayat, Jadwal, Titipan security, dan Laporan.

Untuk pengembangan frontend dengan hot reload, jalankan backend pada terminal pertama, lalu pada terminal kedua:

```powershell
cd frontend
npm.cmd run dev
```

Buka <http://127.0.0.1:5173>. Vite meneruskan request `/api` ke backend di port 8000. Perubahan React akan terlihat langsung; untuk memeriksa cara produksi, build ulang dan buka alamat port 8000.

## Skenario demo

1. Jalankan aplikasi dan buat akun petugas pertama. Logout, lalu login kembali.
2. Di **Ambil ATK**, cari `A408`. Periksa inventaris dan jadwal hari itu, pilih sesi yang sesuai, masukkan NPM atau nama, lalu simpan.
3. Cari `A408` lagi untuk melihat peminjam aktif. Buka detailnya; coba batalkan sesi aktif terakhir untuk melihat validasi sistem.
4. Di **Kembalikan ATK**, isi checklist dan catat pengembalian. Riwayat ruangan menampilkan transaksi terbaru di bagian atas.
5. Ulangi pengambilan lalu tutup sebagai **Titip Security**. Di menu tersebut, centang konfirmasi pemeriksaan paket dan pilih **Diterima BAAK**; setelah diterima, ruangan tersedia kembali.
6. Coba alur **Serah terima**, **Koreksi**, dan **Tutup sebagai hilang** dari detail peminjaman. Jadwal dapat dibuka sebagai referensi baca saja.
7. Di **Laporan**, pilih rentang tanggal dan unduh CSV untuk dibuka di Excel.
8. Muat ulang halaman `/aktif`, `/riwayat`, atau `/jadwal`. Route React harus tetap terbuka tanpa 404.
9. Di **Riwayat**, ubah peminjam/catatan dengan alasan. Transaksi tertutup yang keliru dapat dihapus permanen dengan alasan; log audit tetap tercatat.
10. Di **Jadwal**, tandai No Class untuk jadwal hari ini yang belum dipakai transaksi. Di **Pengelolaan**, tambah/ubah/arsipkan ruangan dan inventaris, atau perbarui data melalui CSV seed.

## Perubahan aturan penghapusan

Atas permintaan pengguna, transaksi peminjaman tertutup kini dapat dihapus permanen dari Riwayat, berbeda dari aturan awal PRD yang hanya mengizinkan hapus lunak. Sesi dan checklist ikut dihapus. Event audit tetap disimpan tanpa relasi; detail transaksi yang dihapus disamarkan, dan alasan penghapusan dicatat. Peminjaman aktif dan titipan security yang belum diterima tetap tidak dapat dihapus.

Data seed awal dimuat dari `data/seed/` hanya saat tabel ruangan masih kosong. Database aplikasi dibuat otomatis di `data/atk_uib.sqlite3`; jangan menghapus atau menggantinya saat menjalankan demo.

## Pemeriksaan

```powershell
python -m unittest discover -s tests -v
cd frontend
npm.cmd run build
```

Tes backend menggunakan database sementara. Build frontend menghasilkan `frontend/dist`, yang disajikan oleh FastAPI. Endpoint API berada di `/api`; dokumentasi API tersedia di `/api/docs`.
