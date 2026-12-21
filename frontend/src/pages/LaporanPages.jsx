import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Swal from "sweetalert2";
import { api } from "../api";
import { dasarAlert, konfirmasiAksi, tampilkanError, tampilkanHasil } from "../components/alerts";
import { RoomSearchInput } from "../components/RoomSearchInput";

const tanggalHariIni = () => {
  const parts = new Intl.DateTimeFormat("en", { timeZone: "Asia/Jakarta", year: "numeric", month: "2-digit", day: "2-digit" }).formatToParts(new Date());
  const values = Object.fromEntries(parts.map(({ type, value }) => [type, value]));
  return `${values.year}-${values.month}-${values.day}`;
};
const waktu = (v) => v ? new Intl.DateTimeFormat("id-ID", { timeZone: "Asia/Jakarta", dateStyle: "medium", timeStyle: "short" }).format(new Date(v)) : "—";
const labelCara = (v) => ({ kembali: "Kembali biasa", titip_security: "Titip Security", serah_terima: "Serah terima", koreksi: "Koreksi", hilang: "Hilang" }[v] || "Masih aktif");

function Heading({ eyebrow, title, children }) { return <div className="page-heading"><div><span className="eyebrow">{eyebrow}</span><h1>{title}</h1></div>{children}</div>; }
function Sesi({ rows = [] }) { return rows.length ? rows.map((x) => <span className="data-subline" key={x.id}>{x.judul} · {x.pengampu} · {waktu(x.mulai)}–{waktu(x.selesai)} {x.status === "dibatalkan" ? "· Dibatalkan" : ""}</span>) : <span>—</span>; }

export function AktifPage() {
  const [data, setData] = useState(null), [error, setError] = useState("");
  async function load() { try { setData(await api.daftarAktif()); setError(""); } catch (e) { setError(e.message); } }
  useEffect(() => { load(); }, []);
  return <><Heading eyebrow="TRANSAKSI BERJALAN" title="ATK aktif" />
    {error && <p className="notice notice-danger">{error}</p>}{!data ? <p>Memuat daftar...</p> : data.jumlah === 0 ? <section className="data-panel"><p>Tidak ada peminjaman aktif.</p></section> : <section className="data-panel"><div className="table-scroll"><table className="data-table"><thead><tr><th>Ruangan</th><th>Peminjam</th><th>Diambil oleh</th><th>Waktu ambil</th><th>Sesi aktif</th><th>Batas</th><th>Status</th><th></th></tr></thead><tbody>{data.peminjaman.map((p) => <tr key={p.id}><td><strong>{p.kode_ruangan}</strong><span className="data-subline">{p.nama_ruangan}</span></td><td>{p.peminjam}</td><td>{p.petugas_ambil}</td><td>{waktu(p.diambil_pada)}</td><td><Sesi rows={p.sesi}/></td><td>{waktu(p.batas_belum_kembali)}</td><td><span className={`status-badge ${p.status === "Belum Kembali" ? "status-danger" : "status-navy"}`}>{p.status}</span></td><td><Link className="button button-secondary button-small" to={`/peminjaman/${p.id}`}>Detail</Link></td></tr>)}</tbody></table></div></section>}</>;
}

export function TitipanPage() {
  const [rows, setRows] = useState(null), [error, setError] = useState("");
  const [checked, setChecked] = useState({});
  async function load() { try { setRows((await api.daftarTitipan()).titipan); setError(""); } catch (e) { setError(e.message); } }
  useEffect(() => { load(); }, []);
  async function terima(item) {
    const result = await konfirmasiAksi({ title: "Terima paket titipan?", ringkasan: `Konfirmasi bahwa paket ${item.kode_ruangan} untuk ${item.peminjam} sudah diperiksa.`, labelSimpan: "Diterima BAAK", simpan: () => api.terimaTitipan(item.peminjaman_id) });
    if (result.isConfirmed) { await tampilkanHasil({ title: "Titipan diterima", text: `Ruangan ${item.kode_ruangan} kini tersedia.` }); await load(); }
  }
  return <><Heading eyebrow="PENERIMAAN PAKET" title="Titipan security" />{error && <p className="notice notice-danger">{error}</p>}{rows === null ? <p>Memuat daftar...</p> : !rows.length ? <section className="data-panel"><p>Tidak ada titipan yang menunggu penerimaan.</p></section> : <div className="data-card-list">{rows.map((x) => <article className="data-panel" key={x.peminjaman_id}><div className="panel-title-row"><div><span className="eyebrow">{x.kode_ruangan} · {x.nama_ruangan}</span><h2>{x.peminjam}</h2></div><span className="status-badge status-warning">Menunggu BAAK</span></div><dl className="data-facts"><div><dt>Waktu kembali</dt><dd>{waktu(x.waktu_kembali)}</dd></div><div><dt>Dicatat oleh</dt><dd>{x.petugas_tutup}</dd></div><div><dt>Kelengkapan</dt><dd>{x.kelengkapan || "—"}</dd></div></dl>{x.catatan_tutup && <p>{x.catatan_tutup}</p>}<label className="check-row"><input type="checkbox" checked={Boolean(checked[x.peminjaman_id])} onChange={(e) => setChecked((current) => ({ ...current, [x.peminjaman_id]: e.target.checked }))} /><span>Saya sudah memeriksa paket</span></label><button className="button button-primary" disabled={!checked[x.peminjaman_id]} onClick={() => terima(x)}>Diterima BAAK</button></article>)}</div>}</>;
}

export function RiwayatPage() {
  const [kode, setKode] = useState(""), [data, setData] = useState(null), [busy, setBusy] = useState(false);
  async function search(e) { e.preventDefault(); setBusy(true); setData(null); try { setData(await api.riwayatRuangan(kode)); } catch (err) { await tampilkanError(err.message); } finally { setBusy(false); } }
  async function editLoan(p) {
    const form = document.createElement("div"); form.className = "alert-form-fields";
    const makeField = (label, value, maxLength) => {
      const wrapper = document.createElement("label"); wrapper.className = "swal-field-label"; wrapper.textContent = label;
      const input = document.createElement("input"); input.className = "swal2-input atk-alert-input"; input.value = value || ""; input.maxLength = maxLength;
      wrapper.append(input); form.append(wrapper); return input;
    };
    const borrower = makeField("Peminjam", p.peminjam, 120);
    const note = makeField("Catatan ambil", p.catatan_ambil, 500);
    const reason = makeField("Alasan perubahan (wajib)", "", 500);
    const result = await Swal.fire({ ...dasarAlert(), title: "Ubah data peminjaman", html: form, showCancelButton: true, confirmButtonText: "Simpan perubahan", cancelButtonText: "Batal", reverseButtons: true, preConfirm: () => {
      if (!reason.value.trim()) { Swal.showValidationMessage("Alasan perubahan wajib diisi."); return false; }
      return { peminjam: borrower.value.trim(), catatan_ambil: note.value.trim(), alasan: reason.value.trim() };
    } });
    if (!result.isConfirmed) return;
    try { await api.ubahPeminjaman(p.id, result.value); await tampilkanHasil({ title: "Data diperbarui", text: "Perubahan dan alasannya tercatat di audit log." }); await api.riwayatRuangan(kode).then(setData); }
    catch (err) { await tampilkanError(err.message); }
  }
  async function deleteLoan(p) {
    const reason = await Swal.fire({ ...dasarAlert(), icon: "warning", title: "Hapus transaksi permanen?", text: "Transaksi, sesi, dan checklist akan hilang dari riwayat. Tindakan ini tidak dapat dibatalkan. Log audit tetap disimpan.", input: "text", inputLabel: "Alasan penghapusan wajib", inputAttributes: { maxlength: 500 }, showCancelButton: true, confirmButtonText: "Lanjutkan", cancelButtonText: "Batal", reverseButtons: true, inputValidator: (value) => value.trim() ? undefined : "Alasan wajib diisi." });
    if (!reason.isConfirmed) return;
    const result = await konfirmasiAksi({ title: "Konfirmasi penghapusan permanen", ringkasan: `${p.kode_ruangan} · ${p.peminjam}. Transaksi tidak dapat dipulihkan.`, labelSimpan: "Hapus permanen", simpan: () => api.hapusPeminjamanPermanen(p.id, reason.value) });
    if (result.isConfirmed) { await tampilkanHasil({ title: "Transaksi dihapus", text: "Transaksi dihapus dari riwayat. Log audit tetap tersimpan." }); try { setData(await api.riwayatRuangan(kode)); } catch (err) { await tampilkanError(err.message); } }
  }
  return <><Heading eyebrow="PENCATATAN SEBELUMNYA" title="Riwayat per ruangan"/><form className="data-panel data-search" onSubmit={search}><label className="field-label" htmlFor="kode-riwayat">Kode ruangan</label><div className="search-inline"><RoomSearchInput id="kode-riwayat" value={kode} onChange={(e) => setKode(e.target.value)}/><button className="button button-primary" disabled={busy}>{busy ? "Mencari..." : "Cari riwayat"}</button></div></form>{data && <><div className="panel-title-row"><h2>{data.kode_ruangan} · {data.nama_ruangan}</h2><span>Peminjam terakhir: <strong>{data.peminjam_terakhir || "Belum ada"}</strong></span></div>{!data.jumlah ? <section className="data-panel">Belum ada transaksi.</section> : <div className="data-card-list">{data.peminjaman.map((p) => <article className={`data-panel${p.dihapus_pada ? " deleted-record" : ""}`} key={p.id}><div className="panel-title-row"><div><h2><Link to={`/peminjaman/${p.id}`}>{p.peminjam}</Link></h2><span className="data-subline">Diambil {waktu(p.diambil_pada)} oleh {p.petugas_ambil}</span></div><span className="status-badge status-navy">{labelCara(p.cara_tutup)}</span></div><Sesi rows={p.sesi}/><dl className="data-facts"><div><dt>Pengembali</dt><dd>{p.pengembali || "—"}</dd></div><div><dt>Waktu kembali</dt><dd>{waktu(p.waktu_kembali)}</dd></div><div><dt>Kelengkapan</dt><dd>{p.kelengkapan || "—"}</dd></div><div><dt>Petugas tutup</dt><dd>{p.petugas_tutup || "—"}</dd></div><div><dt>Diterima BAAK</dt><dd>{waktu(p.diterima_baak_pada)}</dd></div>{p.dihapus_pada && <><div><dt>Dihapus oleh</dt><dd>{p.dihapus_oleh_nama} · {waktu(p.dihapus_pada)}</dd></div><div><dt>Alasan hapus</dt><dd>{p.alasan_hapus}</dd></div></>}</dl><div className="chip-row">{p.penanda.length ? p.penanda.map((m) => <span className="marker-chip" key={m}>{m}</span>) : <span className="data-subline">Tanpa penanda</span>}</div>{p.catatan_tutup && <p>Catatan: {p.catatan_tutup}</p>}<div className="action-row"><button type="button" className="button button-secondary button-small" disabled={Boolean(p.dihapus_pada)} onClick={() => editLoan(p)}>Ubah peminjam/catatan</button><button type="button" className="button button-danger button-small" disabled={Boolean(p.aktif || (p.cara_tutup === "titip_security" && !p.diterima_baak_pada))} title={p.aktif ? "Peminjaman aktif tidak dapat dihapus permanen" : p.cara_tutup === "titip_security" && !p.diterima_baak_pada ? "Titipan belum diterima BAAK" : "Hapus permanen"} onClick={() => deleteLoan(p)}>Hapus permanen</button></div></article>)}</div>}</>}</>;
}

export function JadwalPage() {
  const [tanggal, setTanggal] = useState(tanggalHariIni()), [data, setData] = useState(null), [error, setError] = useState("");
  async function load(value = tanggal) { try { const result = await api.jadwal(value); setTanggal(result.tanggal); setData(result); setError(""); } catch (e) { setError(e.message); } }
  useEffect(() => { load(); }, []);
  const rooms = Object.groupBy ? Object.groupBy(data?.jadwal || [], (j) => j.kode_ruangan) : (data?.jadwal || []).reduce((acc, j) => ((acc[j.kode_ruangan] ||= []).push(j), acc), {});
  async function noClass(row) { const result = await konfirmasiAksi({ title: "Tandai No Class?", ringkasan: `${row.kode_ruangan} · ${row.judul}. Aksi hanya berlaku sebelum sesi dipakai peminjaman.`, labelSimpan: "Tandai No Class", simpan: () => api.tandaiNoClass(row.id) }); if (result.isConfirmed) { await tampilkanHasil({ title: "Jadwal ditandai No Class", text: row.judul }); await load(); } }
  return <><Heading eyebrow="REFERENSI HARIAN" title="Jadwal kuliah dan kegiatan"/><form className="data-panel data-search" onSubmit={(e) => { e.preventDefault(); load(); }}><label className="field-label" htmlFor="tanggal-jadwal">Tanggal</label><div className="search-inline"><input id="tanggal-jadwal" type="date" className="text-input" value={tanggal} onChange={(e) => setTanggal(e.target.value)}/><button className="button button-primary">Tampilkan jadwal</button></div></form>{error && <p className="notice notice-danger">{error}</p>}{data && (!data.jumlah ? <section className="data-panel">Tidak ada jadwal pada tanggal ini.</section> : <div className="data-card-list">{Object.entries(rooms).map(([kode, list]) => <section className="data-panel" key={kode}><div className="panel-title-row"><h2>{kode} · {list[0].nama_ruangan}</h2><span>{list.length} sesi</span></div><div className="data-card-list">{list.map((x) => <article className="schedule-row" key={x.id}><time>{waktu(x.mulai)}–{waktu(x.selesai)}</time><div><strong>{x.judul}</strong><span className="data-subline">{x.jenis === "kuliah" ? "Kuliah" : "Kegiatan"} · {x.pengampu}{x.kelas_peserta ? ` · ${x.kelas_peserta}` : ""}</span></div>{x.bentrok && <span className="status-badge status-danger">Bentrok</span>}{x.no_class ? <span className="status-badge status-warning">No Class</span> : tanggal === tanggalHariIni() && <button className="button button-secondary button-small" onClick={() => noClass(x)}>Tandai No Class</button>}</article>)}</div></section>)}</div>)}</>;
}

export function LaporanPage() {
  const today = tanggalHariIni(); const [mulai, setMulai] = useState(today), [sampai, setSampai] = useState(today), [busy, setBusy] = useState(false);
  async function download(e) { e.preventDefault(); setBusy(true); try { const result = await api.unduhLaporan(mulai, sampai); const url = URL.createObjectURL(result.blob); const a = document.createElement("a"); a.href = url; a.download = result.filename; a.click(); URL.revokeObjectURL(url); await tampilkanHasil({ title: "Laporan siap", text: "File CSV berhasil diunduh." }); } catch (err) { await tampilkanError(err.message); } finally { setBusy(false); } }
  return <><Heading eyebrow="REKAP TRANSAKSI" title="Laporan CSV"/><form className="data-panel data-search" onSubmit={download}><p>Pilih rentang tanggal waktu ambil. File CSV menggunakan UTF-8 dengan BOM agar terbaca baik di Excel.</p><div className="search-inline"><label className="field-label">Dari<input type="date" className="text-input" value={mulai} max={sampai} onChange={(e) => setMulai(e.target.value)} required/></label><label className="field-label">Sampai<input type="date" className="text-input" value={sampai} min={mulai} onChange={(e) => setSampai(e.target.value)} required/></label><button className="button button-primary" disabled={busy}>{busy ? "Menyiapkan..." : "Unduh CSV"}</button></div></form></>;
}
