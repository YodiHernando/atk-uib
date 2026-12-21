# DESIGN.md — Sistem Desain ATK UIB (React)

## 1. Arah visual
Panel kerja untuk petugas BAAK. Tampilannya tenang, terang, dan mudah dipindai. Prioritas utamanya adalah kode ruangan, status ATK, nama peminjam, checklist, dan pesan hasil. Warna mengikuti identitas UIB, tetapi bentuk layout mengikuti tugas petugas, bukan website pemasaran. Logo dan warna dipakai sebagai identitas, tidak sebagai dekorasi.

## 2. Token warna
Ditulis di `:root` pada `frontend/src/styles.css`. Komponen tidak boleh menulis kode warna langsung.

```css
:root {
  --color-primary: #FABF00;        /* aksen, fokus, tanda pilihan */
  --color-primary-border: #F8B600;
  --color-navy: #2A3955;           /* sidebar, tombol utama, heading */
  --color-navy-deep: #1C244B;
  --color-blue: #173473;
  --color-text: #2A3955;
  --color-text-secondary: #333333;
  --color-text-muted: #69727D;
  --color-background: #F5F7FA;
  --color-surface: #FFFFFF;
  --color-on-action: #FFFFFF;      /* teks/ikon pada tombol dan latar navy */
  --color-border: #E7EBF0;
  --color-success: #24734B;        /* selalu disertai teks */
  --color-warning: #916D00;        /* selalu disertai teks */
  --color-danger: #BD3942;         /* selalu disertai teks */

  --radius-panel: 12px;
  --radius-input: 8px;
  --radius-pill: 999px;
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 24px;
  --space-6: 32px;
}
```

Tema terang menjadi tampilan awal. Tombol **Mode gelap/Mode terang** tersedia di topbar dan halaman login, memakai ikon matahari/bulan serta menyimpan pilihan tema pada perangkat. Tema gelap mempertahankan warna identitas UIB untuk tombol dan navigasi, dengan latar, panel, teks, border, status, serta modal yang disesuaikan agar tetap terbaca.

## 3. Tipografi
- Font utama: `system-ui, -apple-system, "Segoe UI", sans-serif`.
- `Poppins` hanya dipakai jika file fontnya tersedia di `frontend/public/fonts/` dan dimuat lewat `@font-face` lokal. Jangan memuat Google Fonts.
- Judul halaman 24–30 px. Heading panel 14–18 px. Isi 14–16 px. Metadata minimal 12 px.
- Teks status dan instruksi tidak boleh diperkecil hanya agar lebih banyak konten muat.
- Seluruh antarmuka ditampilkan pada skala 110% agar teks dan kontrol mudah dibaca saat ditampilkan atau ditangkap di Figma. Skala diterapkan merata, termasuk navigasi dan dialog.

## 4. Bentuk, jarak, dan area klik
- Radius panel 10–12 px, input 7–9 px, badge berbentuk kapsul.
- Bayangan sangat tipis. Border `--color-border` adalah pemisah utama.
- Spacing kelipatan 4: 4, 8, 12, 16, 20, 24, 32 px.
- Tombol penting minimal tinggi 40 px.
- Tombol aksi memakai latar berwarna dan teks atau ikon putih. Aksi utama memakai navy, aksi sekunder memakai biru, dan aksi berisiko memakai merah. Tombol satu fungsi yang sama harus memakai warna yang sama di semua halaman. Tombol ikon navigasi memakai navy atau latar putih transparan di sidebar.
- Warna isi panel (`--color-surface`) tidak dipakai sebagai warna teks tombol. Gunakan `--color-on-action` agar teks tombol, status navy, dan sidebar tetap putih pada kedua tema.
- Input, dropdown, dan textarea di dalam form memakai tinggi, radius, border, tipografi, dan warna tema yang sama.
- Checkbox checklist dan sesi memakai label yang membungkus seluruh baris, sehingga area klik lebar.
- Hindari kartu di dalam kartu.

## 5. Kerangka aplikasi

### Desktop
- Sidebar navy di kiri, lebar 250–270 px. Berisi logo dari `frontend/public/logo-uib.png` dan nama **ATK UIB**.
- Kelompok **Operasional Harian**: Ambil ATK, Kembalikan ATK, ATK aktif, dan Titipan security.
- Kelompok **Riwayat & Referensi**: Riwayat, Jadwal, dan Laporan.
- Kelompok **Pengelolaan Data**: Ruangan & inventaris.
- Ikon sidebar mengikuti fungsi menu: ambil, kembali, aktivitas berjalan, keamanan titipan, riwayat, kalender, laporan, dan data master. Hindari memakai ikon kotak yang sama untuk beberapa tindakan.
- Serah terima, koreksi, dan tutup hilang tidak ada di sidebar. Ketiganya dibuka dari detail peminjaman atau panel ambil.
- Bagian bawah sidebar: nama petugas dan tombol Logout.
- Topbar: judul halaman, tombol tema, dan tanggal hari ini dalam WIB.
- Konten di atas latar `--color-background`, dengan panel putih berborder.

### Ponsel (lebar di bawah 768 px)
- Sidebar menjadi drawer. Dibuka dengan tombol "Buka menu" (`aria-label`) dan ditutup dengan tombol "Tutup menu" atau klik latar.
- Form satu kolom. Checklist memenuhi lebar layar. Tombol utama mudah dijangkau.
- Tabel dibungkus wadah yang bisa digulir horizontal. Halaman tidak boleh melebar.
- Semua fitur tetap tersedia di ponsel.

## 6. Pola halaman

**Login / setup:** di layar lebar, identitas UIB di kiri dan form di kanan. Di ponsel, form saja. Setiap field memiliki label dan `autocomplete` yang sesuai (`username`, `new-password`, `current-password`). Kredensial default tidak ditampilkan.

**Penutupan peminjaman:** setelah pengembalian, serah terima, koreksi, atau tutup hilang berhasil dan pesan hasil ditutup, petugas kembali ke halaman **Ambil ATK**. Di detail peminjaman, status setiap sesi dan tombol aksinya memakai kolom yang sejajar.

**Ambil ATK:**
1. Heading dengan tanggal hari ini.
2. Input **Kode ruangan** yang besar, dengan fokus awal dan teks bantuan: "Contoh: A408. Spasi dan tanda hubung diabaikan." Tekan Enter untuk mencari.
   Semua pencarian kode ruangan memakai pola field yang sama: ikon pencarian di dalam field, tinggi 48 px, dan teks kode yang tegas.
3. Setelah kode dikenali, panel ruangan dan inventaris tetap terlihat di atas form.
4. Jika ada peminjaman aktif, panel status dengan nama peminjam, waktu ambil, batas, dan tombol **Lihat peminjaman**, **Kembalikan**, serta **Serah terima**. Form ambil disembunyikan.
5. Jika titipan belum diterima, panel menjelaskan bahwa paket ada di security, dengan tautan ke Titipan.
6. Jika tersedia:
   - Checklist inventaris dengan checkbox "Dibawa", default dicentang.
   - Daftar sesi hari itu. Sesi terdeteksi sudah tercentang. Jika petugas wajib memilih, tidak ada yang tercentang dan muncul kotak "Pilih sesi yang benar".
   - Peringatan bentrok jika ada.
   - Bagian lipat **Tidak terjadwal (sesi manual)** berisi jam mulai, jam selesai, dan keterangan wajib.
   - Field NPM atau nama (wajib), catatan, dan tombol **Tinjau**.

**Kembalikan ATK:**
- Ringkasan peminjaman aktif berada di atas checklist.
- Checklist memakai inventaris yang sama dengan halaman Ambil. Setiap baris berisi checkbox, nama item, dan jumlah.
- Kondisi, pengembali, dan pilihan "Kembali biasa" atau "Titip security" berada di luar checklist.
- Jika pengembali kosong atau ada item tidak diterima, field catatan diberi tanda bintang dengan teks "Wajib diisi".

**Serah terima:**
- Dua blok berurutan. Blok pertama berisi peminjam lama dan hanya dibaca. Blok kedua berisi peminjam baru.
- Di antara keduanya, checklist "Barang yang dibawa ke peminjam baru".
- Jika ada barang tidak dicentang, muncul kotak peringatan: "Barang tidak dicentang dicatat sebagai tidak kembali pada peminjam lama."

**Koreksi:**
- Field waktu kembali dengan tipe datetime-local. Teks bantuan menyebut zona WIB.
- Kotak peringatan: "Koreksi tidak bisa dipakai untuk titipan security. Gunakan Kembali biasa."
- Field alasan wajib dengan teks bantuan contoh.

**Tutup sebagai hilang:**
- Kotak peringatan bertipe bahaya dengan teks: "Ruangan akan kembali Tersedia dan peminjaman ditutup. Inventaris tidak berubah otomatis."
- Checklist dengan teks "Tidak dicentang berarti hilang".
- Alasan wajib, minimal 10 karakter.

**Detail peminjaman:**
- Heading berisi kode ruangan dan badge status. Di bawahnya, data peminjam, petugas ambil, waktu ambil, dan batas.
- Bar aksi: Kembalikan, Serah terima, Koreksi, Tutup sebagai hilang. Tombol bahaya berada paling kanan dan dipisah.
- Tabel sesi dengan kolom: mata kuliah atau kegiatan, pengampu, kelas peserta, jam, penanda, status, dan aksi. Tombol **Batalkan** hanya untuk sesi aktif.
- Bagian **Tambah sesi** berupa form dengan pilihan jadwal atau sesi manual. Tombol **Tambah sesi manual** diberi jarak dari daftar sesi atau pesan kosong di atasnya.

**ATK aktif:**
- Tabel dengan kolom kode ruangan, peminjam, waktu ambil, sesi, batas, status, dan tombol **Buka**.
- Baris Belum Kembali berada di atas dan memakai badge merah.
- Daftar dimuat saat halaman dibuka; tidak ada tombol muat ulang terpisah.
- Di ponsel, tombol aksi menumpuk di bawah setiap baris.

**Titipan security:** tabel dengan badge "Dititip Security" dan tombol "Diterima BAAK". Konfirmasi memakai SweetAlert dengan checkbox wajib "Saya sudah memeriksa paket".

**Riwayat:** kolom pencarian kode ruangan. Hasil terbaru di atas. Setiap baris bisa dilipat untuk melihat catatan dan penanda lengkap.
Transaksi tertutup menyediakan aksi **Hapus permanen** dengan alasan dan dua konfirmasi. Transaksi aktif dan titipan yang belum diterima tidak dapat dihapus. Setelah dihapus, transaksi hilang dari riwayat; audit trail tetap disimpan.

**Jadwal:**
- Pilih tanggal. Dikelompokkan per ruangan, diurutkan berdasarkan jam.
- Bentrok ditampilkan sebagai kotak peringatan bertulisan "Bentrok", bukan hanya warna merah.

**Laporan:** pilihan rentang tanggal dan tombol "Unduh CSV".

## 7. Status, penanda, dan feedback

| Keadaan | Tampilan |
|---|---|
| Tersedia | Badge hijau bertulisan "Tersedia" |
| Dipinjam | Badge navy bertulisan "Dipinjam", dengan nama peminjam dan waktu ambil |
| Belum Kembali | Badge merah bertulisan "Belum Kembali", dengan batas waktu |
| Dititip Security | Badge amber bertulisan "Dititip Security", dengan keterangan "BAAK perlu menerima" |
| Sesi dibatalkan | Teks abu-abu bertulisan "Dibatalkan", dengan alasan pada tooltip dan detail |
| Penanda | Chip kecil dengan teks: Tidak Terjadwal, Ambil Lebih Awal, Tidak Lengkap, Serah Terima, Dikoreksi, Hilang, Sesi Tambahan |
| Memuat | Spinner kecil dengan teks spesifik, misalnya "Mencari kode ruangan…" |
| Kosong | Pesan yang menjelaskan belum ada data dan langkah berikutnya |
| Error validasi | Pesan di dekat field yang salah |
| Error operasi | SweetAlert merah dengan isi `pesan` dari API |

**Kotak peringatan di halaman:**
- **Info:** latar putih dengan border navy. Untuk keterangan biasa.
- **Peringatan:** latar amber muda dengan teks `--color-warning`. Untuk bentrok dan pilihan yang perlu dicek.
- **Bahaya:** latar merah muda dengan teks `--color-danger`. Untuk tutup hilang dan hapus permanen.

**SweetAlert2:**
- Dipakai untuk login gagal, konfirmasi logout, konfirmasi simpan, konfirmasi serah terima, koreksi, tutup hilang, batalkan sesi, Diterima BAAK, dan hasil ekspor.
- Tombol konfirmasi menyebut tindakannya, misalnya "Simpan peminjaman", "Serahkan paket", atau "Tutup sebagai hilang". Tombol batal berbunyi "Batal".
- Tombol konfirmasi memakai `--color-navy`. Untuk tindakan bahaya, tombol memakai `--color-danger`. Tombol batal memakai abu-abu.
- Alasan wajib diisi dengan input teks di dalam SweetAlert. Tombol konfirmasi tidak aktif sampai alasan terisi.
- Hasil tidak memakai timer. Pengguna menutupnya sendiri.
- Saat request berjalan, tombol berubah menjadi "Menyimpan…" dan dinonaktifkan.
- Pemanggilan SweetAlert dibungkus dalam satu helper di `frontend/src/components/` agar gaya dan perilakunya seragam.

## 8. Aksesibilitas
- Setiap input memiliki `<label htmlFor>` dan `id` yang sama.
- Ikon tanpa teks wajib memiliki `aria-label`.
- Fokus keyboard terlihat: outline 2 px memakai `--color-navy` dengan `:focus-visible`.
- Status dan penanda selalu memakai teks, tidak hanya warna. Kontras teks dan tombol dijaga.
- Hormati `prefers-reduced-motion`. Animasi hanya untuk spinner dan drawer, dan harus singkat.
- Di lebar kecil, informasi penting tidak boleh bergantung pada hover.

## 9. Implementasi CSS
- Gunakan custom properties untuk warna, radius, dan spacing.
- Satu file `frontend/src/styles.css` dengan bagian yang diberi komentar per komponen.
- Jangan memakai style inline untuk sistem desain.
- Ikon berupa SVG inline sederhana. Jangan memakai emoji sebagai ikon kontrol.
- Jangan memakai Tailwind, Bootstrap, atau UI library lain.
- Uji di desktop dan ponsel, termasuk saat SweetAlert muncul dan ditutup.

## 10. Yang dihindari
- Sidebar dengan semua menu sama besar dan sama penting.
- Toast kecil untuk tindakan yang mengubah data.
- Status atau penanda yang hanya dibedakan lewat warna.
- Field tanpa label dan teks abu-abu yang terlalu kecil.
- Gradien, bayangan berat, dan kartu bertumpuk.
- Font, CSS, atau script dari CDN.
- Teks yang menyebut scanner atau barcode.
- Tombol "Tambah jadwal" di UI.
