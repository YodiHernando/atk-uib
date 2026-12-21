import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import Swal from "sweetalert2";

import { api } from "../api";
import { dasarAlert, konfirmasiAksi, mintaAlasan, tampilkanHasil } from "../components/alerts";
import { RoomSearchInput } from "../components/RoomSearchInput";

const tajuk = {
  kembali: { title: "Kembalikan ATK", eyebrow: "PENUTUPAN PEMINJAMAN" },
  serah: { title: "Serah terima", eyebrow: "PEMINJAM BERIKUTNYA" },
  koreksi: { title: "Koreksi pengembalian", eyebrow: "PENCATATAN SUSULAN" },
  hilang: { title: "Tutup sebagai hilang", eyebrow: "PENUTUPAN PEMINJAMAN" },
};

function keDatetimeLocal(value) {
  return value ? value.slice(0, 16) : "";
}

function keISOWib(value) {
  return value ? `${value}:00+07:00` : "";
}

function fmtWib(value, date = false) {
  if (!value) return "—";
  return new Intl.DateTimeFormat("id-ID", {
    timeZone: "Asia/Jakarta",
    ...(date ? { day: "numeric", month: "long", year: "numeric" } : { day: "numeric", month: "short" }),
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

function labelStatusSesi(status) {
  return status === "aktif" ? "Aktif" : status === "dibatalkan" ? "Dibatalkan" : status;
}

export function KembaliPage() { return <FormPeminjaman jenis="kembali" />; }
export function SerahTerimaPage() { return <FormPeminjaman jenis="serah" />; }
export function KoreksiPage() { return <FormPeminjaman jenis="koreksi" />; }
export function HilangPage() { return <FormPeminjaman jenis="hilang" />; }

function FormPeminjaman({ jenis }) {
  const navigate = useNavigate();
  const { id: idRoute } = useParams();
  const [searchParams] = useSearchParams();
  const idParam = idRoute || searchParams.get("id");
  const kodeAwal = searchParams.get("kode") || "";
  const [kode, setKode] = useState(kodeAwal);
  const [loan, setLoan] = useState(null);
  const [room, setRoom] = useState(null);
  const [ids, setIds] = useState([]);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(Boolean(idParam || kodeAwal));
  const [errorText, setErrorText] = useState("");
  const [catatan, setCatatan] = useState("");
  const [kondisi, setKondisi] = useState("");
  const [pengembali, setPengembali] = useState("");
  const [cara, setCara] = useState("kembali");
  const [peminjamBaru, setPeminjamBaru] = useState("");
  const [jadwalIds, setJadwalIds] = useState([]);
  const [manual, setManual] = useState(false);
  const [mulaiManual, setMulaiManual] = useState("");
  const [selesaiManual, setSelesaiManual] = useState("");
  const [keteranganManual, setKeteranganManual] = useState("");
  const [waktuKembali, setWaktuKembali] = useState("");
  const [alasan, setAlasan] = useState("");
  const config = tajuk[jenis];

  async function muatPinjaman(id) {
    const detail = await api.detailPeminjaman(id);
    const roomData = await api.cariRuangan(detail.kode_ruangan);
    setLoan(detail);
    setRoom(roomData);
    setKode(detail.kode_ruangan);
    setIds(detail.inventaris.map((item) => item.id));
    setCara(roomData.cara_kembali_default || "kembali");
    setWaktuKembali(keDatetimeLocal(roomData.waktu_sekarang));
    setMulaiManual(keDatetimeLocal(roomData.sesi_manual_default?.mulai));
    setSelesaiManual(keDatetimeLocal(roomData.sesi_manual_default?.selesai));
    setJadwalIds(roomData.kandidat_sesi.map((item) => item.jadwal_id));
  }

  useEffect(() => {
    if (!idParam && !kodeAwal) return;
    let alive = true;
    (async () => {
      setLoading(true);
      setErrorText("");
      try {
        if (idParam) {
          await muatPinjaman(idParam);
        } else {
          const found = await api.cariRuangan(kodeAwal);
          if (!found.peminjaman_aktif) {
            setErrorText("Tidak ada peminjaman aktif untuk ruangan ini.");
          } else {
            await muatPinjaman(found.peminjaman_aktif.id);
          }
        }
      } catch (error) {
        if (alive && error.status !== 401) setErrorText(error.message);
      } finally {
        if (alive) setLoading(false);
      }
    })();
    return () => { alive = false; };
  }, [idParam, kodeAwal]);

  async function cariPinjaman(event) {
    event.preventDefault();
    setLoading(true);
    setErrorText("");
    setLoan(null);
    try {
      const found = await api.cariRuangan(kode);
      if (!found.peminjaman_aktif) {
        setErrorText("Tidak ada peminjaman aktif untuk ruangan ini.");
      } else {
        await muatPinjaman(found.peminjaman_aktif.id);
      }
    } catch (error) {
      if (error.status !== 401) setErrorText(error.message);
    } finally {
      setLoading(false);
    }
  }

  function toggleItem(itemId, checked) {
    setIds((previous) => checked ? [...new Set([...previous, itemId])] : previous.filter((id) => id !== itemId));
  }

  async function submit(event) {
    event.preventDefault();
    if (!loan) return;
    let payload;
    let save;
    let summary;
    if (jenis === "kembali") {
      payload = { item_diterima: ids, pengembali: pengembali.trim(), kondisi: kondisi.trim(), cara, catatan: catatan.trim() };
      save = () => api.kembali(loan.id, payload);
      summary = `${loan.kode_ruangan} · ${loan.peminjam}. ${cara === "titip_security" ? "Paket dititipkan ke security." : "Paket kembali ke BAAK."}`;
    } else if (jenis === "serah") {
      payload = { peminjam_baru: peminjamBaru.trim(), item_dibawa: ids, jadwal_ids: manual ? [] : jadwalIds,
        sesi_manual: manual ? { mulai: keISOWib(mulaiManual), selesai: keISOWib(selesaiManual), keterangan: keteranganManual.trim() } : null,
        kondisi: kondisi.trim(), catatan: catatan.trim() };
      save = () => api.serahTerima(loan.id, payload);
      summary = `${loan.peminjam} menyerahkan paket ${loan.kode_ruangan} kepada ${payload.peminjam_baru}. Barang yang tidak dicentang dicatat tidak kembali.`;
    } else if (jenis === "koreksi") {
      payload = { waktu_kembali: keISOWib(waktuKembali), item_diterima: ids,
        pengembali: pengembali.trim(), kondisi: kondisi.trim(), alasan: alasan.trim() };
      save = () => api.koreksi(loan.id, payload);
      summary = `Catat waktu kembali ${fmtWib(payload.waktu_kembali)} dengan alasan: ${payload.alasan}`;
    } else {
      payload = { item_diterima: ids, alasan: alasan.trim() };
      save = () => api.hilang(loan.id, payload);
      summary = `Ruangan ${loan.kode_ruangan} akan kembali Tersedia. Inventaris tidak berubah otomatis.`;
    }

    setBusy(true);
    const result = await konfirmasiAksi({
      title: config.title,
      ringkasan: summary,
      labelSimpan: "Konfirmasi dan simpan",
      simpan: async () => {
        try { return await save(); }
        finally { setBusy(false); }
      },
    });
    if (!result.isConfirmed || !result.value) { setBusy(false); return; }
    const info = jenis === "serah"
      ? `Peminjaman baru dibuat untuk ${result.value.peminjam_baru}.`
      : jenis === "hilang"
        ? "Peminjaman ditutup. Ruangan sekarang tersedia."
        : result.value.menunggu_penerimaan_baak
          ? "Paket menunggu penerimaan BAAK dari security."
          : `Kelengkapan: ${result.value.kelengkapan || "Belum tersedia"}.`;
    await tampilkanHasil({ title: "Perubahan tersimpan", text: info });
    navigate("/ambil", { replace: true });
  }

  if (loading) return <div className="page-loading" role="status">Memuat data peminjaman...</div>;
  return (
    <div className="page-stack">
      <section className="page-heading">
        <div><p className="eyebrow">{config.eyebrow}</p><h1>{config.title}</h1>
          <p className="page-subtitle">Periksa detail dan checklist sebelum menyimpan transaksi.</p></div>
      </section>

      {!loan && <section className="form-panel loan-search-panel">
        <h2>Cari peminjaman aktif</h2>
        <form className="room-search-form" onSubmit={cariPinjaman}>
          <label className="sr-only" htmlFor="kode-cari-peminjaman">Kode ruangan</label>
          <RoomSearchInput id="kode-cari-peminjaman" value={kode} onChange={(event) => setKode(event.target.value)} />
          <button className="button button-primary" disabled={loading}>Cari ruangan</button>
        </form>
        {errorText && <p className="inline-message inline-message-error" role="alert">{errorText}</p>}
        {jenis !== "kembali" && <p className="field-help">Anda juga dapat membuka tindakan ini dari detail peminjaman.</p>}
      </section>}

      {loan && <>
        <LoanSummary loan={loan} />
        <form className="page-stack" onSubmit={submit}>
          {(jenis === "kembali" || jenis === "serah" || jenis === "koreksi" || jenis === "hilang") && (
            <section className="form-panel">
              <div className="section-heading-row"><div><p className="eyebrow">CHECKLIST PAKET</p><h2>{jenis === "serah" ? "Barang untuk peminjam baru" : jenis === "hilang" ? "Barang yang ditemukan" : "Barang yang diterima"}</h2></div></div>
              <Checklist items={loan.inventaris} ids={ids} toggle={toggleItem} />
              {ids.length < loan.inventaris.length && <div className="notice-panel notice-warning compact-notice"><span className="notice-symbol">!</span><div><strong>Catatan wajib diisi</strong><p>Barang yang tidak dicentang akan tercatat tidak diterima.</p></div></div>}
            </section>
          )}

          {jenis === "kembali" && <section className="form-panel">
            <h2>Detail pengembalian</h2>
            <div className="borrower-fields">
              <Field label="Nama pengembali (opsional)"><input value={pengembali} maxLength={120} onChange={(event) => setPengembali(event.target.value)} /></Field>
              <Field label="Kondisi paket (opsional)"><input value={kondisi} maxLength={200} onChange={(event) => setKondisi(event.target.value)} placeholder="Contoh: baik" /></Field>
              <Field label="Cara pengembalian"><select value={cara} onChange={(event) => setCara(event.target.value)}><option value="kembali">Kembali biasa</option><option value="titip_security">Titip security</option></select></Field>
              <Field label="Catatan"><textarea value={catatan} maxLength={500} rows={3} onChange={(event) => setCatatan(event.target.value)} required={!pengembali.trim() || ids.length < loan.inventaris.length} placeholder="Wajib jika pengembali tidak diketahui atau ada barang yang tidak diterima." /></Field>
            </div>
          </section>}

          {jenis === "serah" && <>
            <section className="form-panel">
              <h2>Peminjam berikutnya</h2>
              <div className="borrower-fields">
                <Field label="NPM atau nama peminjam baru"><input value={peminjamBaru} maxLength={120} onChange={(event) => setPeminjamBaru(event.target.value)} required /></Field>
                <Field label="Kondisi paket (opsional)"><input value={kondisi} maxLength={200} onChange={(event) => setKondisi(event.target.value)} /></Field>
                <Field label="Catatan"><textarea value={catatan} maxLength={500} rows={3} onChange={(event) => setCatatan(event.target.value)} placeholder="Wajib jika ada barang yang tidak dibawa." /></Field>
              </div>
            </section>
            <SessionChooser room={room} selected={jadwalIds} setSelected={setJadwalIds} manual={manual} setManual={setManual}
              mulai={mulaiManual} setMulai={setMulaiManual} selesai={selesaiManual} setSelesai={setSelesaiManual}
              keterangan={keteranganManual} setKeterangan={setKeteranganManual} />
          </>}

          {jenis === "koreksi" && <section className="form-panel">
            <div className="notice-panel notice-warning compact-notice"><span className="notice-symbol">!</span><div><strong>Koreksi tidak berlaku untuk titipan security.</strong><p>Gunakan hanya untuk pengembalian yang sudah terjadi tetapi belum dicatat.</p></div></div>
            <div className="borrower-fields">
              <Field label="Waktu kembali sebenarnya (WIB)"><input type="datetime-local" value={waktuKembali} onChange={(event) => setWaktuKembali(event.target.value)} required /></Field>
              <Field label="Nama pengembali (opsional)"><input value={pengembali} maxLength={120} onChange={(event) => setPengembali(event.target.value)} /></Field>
              <Field label="Kondisi paket (opsional)"><input value={kondisi} maxLength={200} onChange={(event) => setKondisi(event.target.value)} /></Field>
              <Field label="Alasan koreksi"><textarea value={alasan} maxLength={500} rows={3} onChange={(event) => setAlasan(event.target.value)} required /></Field>
            </div>
          </section>}

          {jenis === "hilang" && <section className="form-panel">
            <div className="notice-panel notice-danger compact-notice"><span className="notice-symbol">!</span><div><strong>Ruangan akan kembali Tersedia.</strong><p>Inventaris tidak berubah otomatis meskipun ada barang yang hilang.</p></div></div>
            <Field label="Alasan kehilangan (minimal 10 karakter)"><textarea value={alasan} minLength={10} maxLength={500} rows={4} onChange={(event) => setAlasan(event.target.value)} required placeholder="Contoh: Sudah dicari di ruangan dan ditanyakan ke peminjam." /></Field>
          </section>}

          <div className="form-actions"><Link className="button button-secondary" to={`/peminjaman/${loan.id}`}>Kembali ke detail</Link>
            <button className="button button-primary" type="submit" disabled={busy}>{busy ? "Menyimpan..." : "Tinjau dan simpan"}</button></div>
        </form>
      </>}
    </div>
  );
}

function Field({ label, children }) {
  return <div className="field-group"><label>{label}</label>{children}</div>;
}

function Checklist({ items, ids, toggle }) {
  if (!items.length) return <p className="empty-inline">Inventaris belum tersedia. Transaksi tetap dapat dicatat.</p>;
  return <div className="checklist-list">{items.map((item) => (
    <label className="checklist-row" key={item.id}>
      <input type="checkbox" checked={ids.includes(item.id)} onChange={(event) => toggle(item.id, event.target.checked)} />
      <span className="checkmark-visual" aria-hidden="true" />
      <span className="checklist-copy"><strong>{item.nama}</strong><small>Jumlah {item.jumlah}</small></span>
    </label>
  ))}</div>;
}

function LoanSummary({ loan }) {
  return <section className="room-summary loan-summary"><div className="room-summary-main"><div className="room-symbol">ATK</div>
    <div className="room-title-group"><span className="eyebrow">{loan.kode_ruangan} · {loan.nama_ruangan}</span><h2>{loan.peminjam}</h2><p>Diambil {fmtWib(loan.diambil_pada)} oleh {loan.petugas_ambil}</p></div>
    <span className={`status-badge ${loan.aktif ? "status-borrowed" : "status-navy"}`}>{loan.status || "Ditutup"}</span></div>
    <div className="room-facts"><div><span>Batas Belum Kembali</span><strong>{fmtWib(loan.batas_belum_kembali)}</strong></div>
      <div><span>Sesi aktif</span><strong>{loan.sesi.filter((item) => item.status === "aktif").length} sesi</strong></div></div>
  </section>;
}

function SessionChooser({ room, selected, setSelected, manual, setManual, mulai, setMulai, selesai, setSelesai, keterangan, setKeterangan }) {
  const [needsChoice, setNeedsChoice] = useState(false);
  useEffect(() => setNeedsChoice(Boolean(room?.perlu_pilih_sesi)), [room]);
  const schedules = useMemo(() => room?.jadwal_hari_ini || [], [room]);
  function toggle(id, checked) { setSelected((old) => checked ? [...new Set([...old, id])] : old.filter((item) => item !== id)); }
  return <section className="form-panel"><div className="section-heading-row"><div><p className="eyebrow">JADWAL</p><h2>Sesi peminjam berikutnya</h2></div><span className="count-label">{schedules.length} sesi</span></div>
    {needsChoice && <div className="notice-panel notice-warning compact-notice"><span className="notice-symbol">!</span><div><strong>Jadwal perlu dipilih petugas</strong><p>Centang sesi yang benar atau gunakan sesi manual.</p></div></div>}
    {schedules.length ? <div className="session-list">{schedules.map((item) => <label className="session-row" key={item.id}>
      <input type="checkbox" disabled={manual} checked={selected.includes(item.id)} onChange={(event) => toggle(item.id, event.target.checked)} />
      <span className="checkmark-visual" aria-hidden="true" /><span className="session-copy"><strong>{item.judul}</strong><span>{item.pengampu}{item.kelas_peserta ? ` · ${item.kelas_peserta}` : ""}</span></span>
      <span className="session-time">{fmtWib(item.mulai)} – {new Intl.DateTimeFormat("id-ID", { timeZone: "Asia/Jakarta", hour: "2-digit", minute: "2-digit" }).format(new Date(item.selesai))}</span>
    </label>)}</div> : <p className="empty-sessions">Tidak ada sesi jadwal hari ini. Gunakan sesi manual.</p>}
    <label className="manual-toggle"><input type="checkbox" checked={manual} onChange={(event) => { setManual(event.target.checked); setSelected([]); }} /><span className="checkmark-visual" aria-hidden="true" /><span><strong>Sesi manual</strong><small>Untuk kelas pengganti atau kegiatan tanpa jadwal.</small></span></label>
    {manual && <div className="manual-fields"><Field label="Mulai (WIB)"><input type="datetime-local" value={mulai} onChange={(event) => setMulai(event.target.value)} required /></Field>
      <Field label="Selesai (WIB)"><input type="datetime-local" value={selesai} onChange={(event) => setSelesai(event.target.value)} required /></Field>
      <Field label="Keterangan sesi"><input value={keterangan} maxLength={200} onChange={(event) => setKeterangan(event.target.value)} required /></Field></div>}
  </section>;
}

export function DetailPeminjamanPage() {
  const { id } = useParams();
  const [loan, setLoan] = useState(null);
  const [room, setRoom] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function load() {
    try {
      const detail = await api.detailPeminjaman(id);
      setLoan(detail);
      setRoom(await api.cariRuangan(detail.kode_ruangan));
    } catch (err) { if (err.status !== 401) setError(err.message); }
  }
  useEffect(() => { load(); }, [id]);

  async function tambahSesi(jadwal_id) {
    setBusy(true);
    const result = await konfirmasiAksi({ title: "Tambah sesi", ringkasan: "Sesi akan ditambahkan ke peminjaman aktif.",
      labelSimpan: "Tambah sesi", simpan: () => api.tambahSesi(id, { jadwal_id }) });
    setBusy(false);
    if (result.isConfirmed && result.value) { await tampilkanHasil({ title: "Sesi ditambahkan", text: `Batas baru ${fmtWib(result.value.batas_belum_kembali)}.` }); await load(); }
  }

  async function tambahManual() {
    const fields = await Swal.fire({
      ...dasarAlert(),
      title: "Tambah sesi manual", html: "<label class='swal-field-label' for='manual-start'>Mulai (WIB)</label><input id='manual-start' class='swal2-input' type='datetime-local'><label class='swal-field-label' for='manual-end'>Selesai (WIB)</label><input id='manual-end' class='swal2-input' type='datetime-local'><label class='swal-field-label' for='manual-desc'>Keterangan</label><input id='manual-desc' class='swal2-input' maxlength='200'>",
      showCancelButton: true, confirmButtonText: "Tinjau sesi", cancelButtonText: "Batal",
      didOpen: () => {
        document.getElementById("manual-start").value = keDatetimeLocal(room.sesi_manual_default?.mulai);
        document.getElementById("manual-end").value = keDatetimeLocal(room.sesi_manual_default?.selesai);
      },
      preConfirm: () => {
        const mulai = document.getElementById("manual-start").value;
        const selesai = document.getElementById("manual-end").value;
        const keterangan = document.getElementById("manual-desc").value.trim();
        if (!mulai || !selesai || !keterangan) { Swal.showValidationMessage("Semua kolom wajib diisi."); return false; }
        return { mulai: keISOWib(mulai), selesai: keISOWib(selesai), keterangan };
      },
    });
    if (!fields.isConfirmed) return;
    setBusy(true);
    const result = await konfirmasiAksi({ title: "Konfirmasi sesi manual", ringkasan: fields.value.keterangan,
      labelSimpan: "Tambah sesi", simpan: () => api.tambahSesi(id, { sesi_manual: fields.value }) });
    setBusy(false);
    if (result.isConfirmed && result.value) { await tampilkanHasil({ title: "Sesi ditambahkan", text: `Batas baru ${fmtWib(result.value.batas_belum_kembali)}.` }); await load(); }
  }

  async function batalkanSesi(sesi) {
    const result = await mintaAlasan({
      title: "Batalkan sesi ini?",
      text: sesi.judul,
      label: "Alasan wajib diisi",
      placeholder: "Contoh: No Class",
      confirmButtonText: "Tinjau pembatalan",
    });
    if (!result.isConfirmed) return;
    setBusy(true);
    const saved = await konfirmasiAksi({ title: "Konfirmasi pembatalan", ringkasan: `${sesi.judul}: ${result.value}`,
      labelSimpan: "Batalkan sesi", simpan: () => api.batalkanSesi(id, { peminjaman_sesi_id: sesi.id, alasan: result.value }) });
    setBusy(false);
    if (saved.isConfirmed && saved.value) { await tampilkanHasil({ title: "Sesi dibatalkan", text: `Batas baru ${fmtWib(saved.value.batas_belum_kembali)}.` }); await load(); }
  }

  if (error) return <div className="page-stack"><p className="inline-message inline-message-error" role="alert">{error}</p><Link className="button button-secondary" to="/ambil">Kembali ke pencarian ruangan</Link></div>;
  if (!loan || !room) return <div className="page-loading" role="status">Memuat detail...</div>;
  const included = new Set(loan.sesi.filter((item) => item.jadwal_id).map((item) => item.jadwal_id));
  const newSchedules = room.jadwal_hari_ini.filter((item) => !included.has(item.id));
  return <div className="page-stack">
    <section className="page-heading"><div><p className="eyebrow">DETAIL TRANSAKSI</p><h1>Peminjaman {loan.kode_ruangan}</h1><p className="page-subtitle">Riwayat transaksi dan sesi yang tercakup.</p></div></section>
    <LoanSummary loan={loan} />
    <section className="form-panel detail-facts"><h2>Informasi peminjaman</h2><dl className="active-loan-details">
      <div><dt>Petugas ambil</dt><dd>{loan.petugas_ambil}</dd></div><div><dt>Waktu ambil</dt><dd>{fmtWib(loan.diambil_pada)}</dd></div>
      <div><dt>Catatan ambil</dt><dd>{loan.catatan_ambil || "—"}</dd></div><div><dt>Waktu kembali</dt><dd>{fmtWib(loan.waktu_kembali, true)}</dd></div>
      <div><dt>Cara tutup</dt><dd>{loan.cara_tutup || "Belum ditutup"}</dd></div><div><dt>Kelengkapan</dt><dd>{loan.kelengkapan || "—"}</dd></div>
      {loan.pengembali && <div><dt>Pengembali</dt><dd>{loan.pengembali}</dd></div>}{loan.catatan_tutup && <div><dt>Catatan tutup</dt><dd>{loan.catatan_tutup}</dd></div>}
    </dl></section>
    <section className="form-panel"><div className="section-heading-row"><div><p className="eyebrow">SESI PEMINJAMAN</p><h2>Jadwal tercakup</h2></div><span className="count-label">{loan.sesi.length} sesi</span></div>
      <div className="detail-session-list">{loan.sesi.map((sesi) => <article className="detail-session-row" key={sesi.id}>
        <div><strong>{sesi.judul}</strong><span>{sesi.pengampu || "Sesi manual"}{sesi.kelas_peserta ? ` · ${sesi.kelas_peserta}` : ""}</span>
          <small>{fmtWib(sesi.mulai)} – {new Intl.DateTimeFormat("id-ID", { timeZone: "Asia/Jakarta", hour: "2-digit", minute: "2-digit" }).format(new Date(sesi.selesai))} · {sesi.penanda}</small></div>
        <span className={`status-badge detail-session-status ${sesi.status === "aktif" ? "status-available" : "status-navy"}`}>{labelStatusSesi(sesi.status)}</span>
        {loan.aktif && sesi.status === "aktif" && <button className="button button-tertiary" type="button" disabled={busy} onClick={() => batalkanSesi(sesi)}>Batalkan sesi</button>}
      </article>)}</div>
    </section>
    {loan.aktif && <section className="form-panel"><div className="section-heading-row"><div><p className="eyebrow">PENGELOLAAN SESI</p><h2>Tambah sesi</h2></div></div>
      {newSchedules.length ? <div className="session-list">{newSchedules.map((item) => <div className="session-row" key={item.id}><span className="session-copy"><strong>{item.judul}</strong><span>{item.pengampu}</span></span><span className="session-time">{fmtWib(item.mulai)}</span><button className="button button-secondary" disabled={busy} onClick={() => tambahSesi(item.id)}>Tambah</button></div>)}</div> : <p className="empty-sessions">Tidak ada sesi lain untuk hari ini.</p>}
      <button className="button button-secondary add-manual-session" disabled={busy} onClick={tambahManual}>Tambah sesi manual</button>
    </section>}
    {loan.aktif && <section className="form-panel"><div className="section-heading-row"><div><p className="eyebrow">TINDAKAN</p><h2>Kelola peminjaman</h2></div></div>
      <div className="form-actions action-link-row"><Link className="button button-primary" to={`/kembali?id=${loan.id}`}>Kembalikan</Link><Link className="button button-secondary" to={`/serah-terima?id=${loan.id}`}>Serah terima</Link><Link className="button button-secondary" to={`/koreksi?id=${loan.id}`}>Koreksi</Link><Link className="button button-danger" to={`/hilang?id=${loan.id}`}>Tutup sebagai hilang</Link></div>
    </section>}
    <Link className="button button-secondary back-link" to="/ambil">Kembali ke pencarian ruangan</Link>
  </div>;
}
