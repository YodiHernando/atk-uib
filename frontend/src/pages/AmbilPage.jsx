import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { api } from "../api";
import {
  buatRingkasanAmbil,
  konfirmasiAmbil,
  tampilkanError,
  tampilkanHasil,
} from "../components/alerts";
import { Icon } from "../components/Icons";
import { RoomSearchInput } from "../components/RoomSearchInput";

function waktuWib(value, options = {}) {
  if (!value) return "—";
  return new Intl.DateTimeFormat("id-ID", {
    timeZone: "Asia/Jakarta",
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    ...options,
  }).format(new Date(value));
}

function nilaiDatetimeLocal(value) {
  return value ? value.slice(0, 16) : "";
}

function isoWibDariInput(value) {
  return value ? `${value}:00+07:00` : "";
}

function penandaSesi(value) {
  const labels = {
    pasti: "Pasti",
    ambil_lebih_awal: "Ambil lebih awal",
    tambahan: "Sesi tambahan",
    tidak_terjadwal: "Tidak terjadwal",
  };
  return labels[value] || value;
}

export function AmbilPage() {
  const kodeRef = useRef(null);
  const [kode, setKode] = useState("");
  const [ruangan, setRuangan] = useState(null);
  const [mencari, setMencari] = useState(false);
  const [peminjam, setPeminjam] = useState("");
  const [catatan, setCatatan] = useState("");
  const [itemDibawa, setItemDibawa] = useState([]);
  const [jadwalDipilih, setJadwalDipilih] = useState([]);
  const [modeManual, setModeManual] = useState(false);
  const [mulaiManual, setMulaiManual] = useState("");
  const [selesaiManual, setSelesaiManual] = useState("");
  const [keteranganManual, setKeteranganManual] = useState("");
  const [pesanForm, setPesanForm] = useState("");
  const [menyimpan, setMenyimpan] = useState(false);

  useEffect(() => {
    kodeRef.current?.focus();
  }, []);

  async function cari(kodeCari = kode) {
    const trimmed = kodeCari.trim();
    if (!trimmed) {
      setPesanForm("Masukkan kode ruangan terlebih dahulu.");
      kodeRef.current?.focus();
      return;
    }
    setMencari(true);
    setPesanForm("");
    setRuangan(null);
    try {
      const hasil = await api.cariRuangan(trimmed);
      setRuangan(hasil);
      setPeminjam("");
      setCatatan("");
      setItemDibawa(hasil.inventaris.map((item) => item.id));
      setJadwalDipilih(hasil.kandidat_sesi.map((item) => item.jadwal_id));
      setModeManual(false);
      setMulaiManual(nilaiDatetimeLocal(hasil.sesi_manual_default?.mulai));
      setSelesaiManual(nilaiDatetimeLocal(hasil.sesi_manual_default?.selesai));
      setKeteranganManual("");
    } catch (error) {
      if (error.status !== 401) await tampilkanError(error.message);
    } finally {
      setMencari(false);
    }
  }

  function toggleItem(itemId, checked) {
    setItemDibawa((current) => checked
      ? [...new Set([...current, itemId])]
      : current.filter((id) => id !== itemId));
  }

  function toggleJadwal(jadwalId, checked) {
    setJadwalDipilih((current) => checked
      ? [...new Set([...current, jadwalId])]
      : current.filter((id) => id !== jadwalId));
  }

  function toggleModeManual(checked) {
    setModeManual(checked);
    setPesanForm("");
    if (checked) {
      setJadwalDipilih([]);
      setMulaiManual(nilaiDatetimeLocal(ruangan?.sesi_manual_default?.mulai));
      setSelesaiManual(nilaiDatetimeLocal(ruangan?.sesi_manual_default?.selesai));
    } else {
      setJadwalDipilih(ruangan?.kandidat_sesi?.map((item) => item.jadwal_id) || []);
    }
  }

  async function handleTinjau(event) {
    event.preventDefault();
    setPesanForm("");
    if (!peminjam.trim()) {
      setPesanForm("Nama atau NPM peminjam wajib diisi.");
      return;
    }
    if (!modeManual && jadwalDipilih.length === 0) {
      setPesanForm("Pilih sesi jadwal atau gunakan sesi manual.");
      return;
    }
    if (modeManual && (!mulaiManual || !selesaiManual || !keteranganManual.trim())) {
      setPesanForm("Waktu mulai, waktu selesai, dan keterangan sesi manual wajib diisi.");
      return;
    }

    const sesiManual = modeManual
      ? {
          mulai: isoWibDariInput(mulaiManual),
          selesai: isoWibDariInput(selesaiManual),
          keterangan: keteranganManual.trim(),
        }
      : null;
    const payload = {
      kode_ruangan: ruangan.kode_ruangan,
      peminjam: peminjam.trim(),
      catatan: catatan.trim(),
      item_dibawa: itemDibawa,
      jadwal_ids: modeManual ? [] : jadwalDipilih,
      sesi_manual: sesiManual,
    };
    const jadwalById = new Map(ruangan.jadwal_hari_ini.map((item) => [item.id, item]));
    const namaBarang = ruangan.inventaris
      .filter((item) => itemDibawa.includes(item.id))
      .map((item) => item.nama);
    const namaSesi = jadwalDipilih
      .map((id) => jadwalById.get(id)?.judul)
      .filter(Boolean);

    const konfirmasi = await konfirmasiAmbil({
      summary: buatRingkasanAmbil({
        kode: ruangan.kode_ruangan,
        peminjam: payload.peminjam,
        barang: namaBarang,
        sesi: namaSesi,
        manual: sesiManual?.keterangan,
      }),
      simpan: async () => {
        setMenyimpan(true);
        try {
          return await api.ambil(payload);
        } finally {
          setMenyimpan(false);
        }
      },
    });

    if (!konfirmasi.isConfirmed || !konfirmasi.value) return;
    await tampilkanHasil({
      title: "Peminjaman tersimpan",
      text: `${konfirmasi.value.kode_ruangan} · ${konfirmasi.value.peminjam}`,
    });
    await cari(ruangan.kode_ruangan);
  }

  const itemsTidakDibawa = ruangan
    ? ruangan.inventaris.filter((item) => !itemDibawa.includes(item.id))
    : [];

  return (
    <div className="page-stack">
      <section className="page-heading">
        <div>
          <p className="eyebrow">TRANSAKSI RUANGAN</p>
          <h1>Ambil ATK</h1>
          <p className="page-subtitle">Catat siapa yang membawa paket dan sesi penggunaan ruangannya.</p>
        </div>
        <div className="heading-date">
          <span className="heading-date-label">HARI INI · WIB</span>
          <strong>{waktuWib(ruangan?.waktu_sekarang, { weekday: "long", year: "numeric" }).split(",")[0] || "Waktu mengikuti server"}</strong>
        </div>
      </section>

      <section className="search-panel" aria-labelledby="room-search-title">
        <div className="search-panel-heading">
          <div className="search-icon-wrap"><Icon name="room" size={22} /></div>
          <div>
            <h2 id="room-search-title">Cari ruangan</h2>
            <p>Masukkan kode yang disebutkan peminjam.</p>
          </div>
        </div>
        <form className="room-search-form" onSubmit={(event) => { event.preventDefault(); cari(); }}>
          <label className="sr-only" htmlFor="kode-ruangan">Kode ruangan</label>
          <RoomSearchInput
            id="kode-ruangan"
            inputRef={kodeRef}
            value={kode}
            onChange={(event) => setKode(event.target.value)}
            ariaDescribedBy="kode-help kode-error"
          />
          <button className="button button-primary search-submit" type="submit" disabled={mencari}>
            {mencari ? <><span className="button-spinner" />Mencari…</> : "Cari ruangan"}
          </button>
        </form>
        <p id="kode-help" className="field-help search-help">Spasi dan tanda hubung diabaikan. Contoh: A-408 atau A 408.</p>
        <p id="kode-error" className={`inline-message${pesanForm ? " inline-message-error" : ""}`} aria-live="polite">
          {pesanForm && !ruangan ? pesanForm : ""}
        </p>
      </section>

      {ruangan && <RingkasanRuangan ruangan={ruangan} />}

      {ruangan?.status === "Dipinjam" || ruangan?.status === "Belum Kembali" ? (
        <PeminjamanAktif ruangan={ruangan} />
      ) : null}

      {ruangan?.status === "Dititip Security" && (
        <section className="notice-panel notice-warning" role="status">
          <span className="notice-symbol" aria-hidden="true">!</span>
          <div>
            <h2>Paket ada di security</h2>
            <p>Tunggu sampai BAAK menerima paket sebelum mencatat peminjaman baru.</p>
          </div>
        </section>
      )}

      {ruangan?.status === "Tersedia" && (
        <form className="borrow-form" onSubmit={handleTinjau}>
          <section className="form-panel" aria-labelledby="inventory-title">
            <div className="section-heading-row">
              <div>
                <p className="eyebrow">PAKET RUANGAN</p>
                <h2 id="inventory-title">Inventaris yang dibawa</h2>
              </div>
              {ruangan.inventaris.length > 0 && <span className="count-label">{ruangan.inventaris.length} jenis barang</span>}
            </div>
            {ruangan.inventaris.length === 0 ? (
              <div className="empty-inline">
                <span className="empty-inline-icon"><Icon name="box" /></span>
                <div><strong>Inventaris belum tersedia</strong><p>Petugas dapat melanjutkan tanpa checklist dan menambahkan catatan bila perlu.</p></div>
              </div>
            ) : (
              <div className="checklist-list">
                {ruangan.inventaris.map((item) => (
                  <label className="checklist-row" key={item.id}>
                    <input
                      type="checkbox"
                      checked={itemDibawa.includes(item.id)}
                      onChange={(event) => toggleItem(item.id, event.target.checked)}
                    />
                    <span className="checkmark-visual" aria-hidden="true" />
                    <span className="checklist-copy"><strong>{item.nama}</strong><small>Dibawa</small></span>
                    <span className="quantity-label">Jumlah <strong>{item.jumlah}</strong></span>
                  </label>
                ))}
              </div>
            )}
            {itemsTidakDibawa.length > 0 && (
              <div className="notice-panel notice-warning compact-notice">
                <span className="notice-symbol" aria-hidden="true">!</span>
                <div><strong>Catatan wajib diisi</strong><p>Barang yang tidak dicentang tidak dibawa ke ruangan.</p></div>
              </div>
            )}
          </section>

          <section className="form-panel" aria-labelledby="sessions-title">
            <div className="section-heading-row">
              <div>
                <p className="eyebrow">JADWAL HARI INI</p>
                <h2 id="sessions-title">Pilih sesi</h2>
              </div>
              <span className="count-label">{ruangan.jadwal_hari_ini.length} sesi</span>
            </div>

            {ruangan.perlu_pilih_sesi && (
              <div className="notice-panel notice-warning compact-notice" role="alert">
                <span className="notice-symbol" aria-hidden="true">!</span>
                <div><strong>Pilih sesi yang benar</strong><p>Jadwal berdekatan atau bertabrakan. Tidak ada sesi yang dipilih otomatis.</p></div>
              </div>
            )}

            {ruangan.jadwal_hari_ini.length === 0 ? (
              <p className="empty-sessions">Belum ada sesi jadwal untuk ruangan ini hari ini. Gunakan sesi manual bila diperlukan.</p>
            ) : (
              <div className="session-list">
                {ruangan.jadwal_hari_ini.map((sesi) => (
                  <label className="session-row" key={sesi.id}>
                    <input
                      type="checkbox"
                      checked={jadwalDipilih.includes(sesi.id)}
                      disabled={modeManual}
                      onChange={(event) => toggleJadwal(sesi.id, event.target.checked)}
                    />
                    <span className="checkmark-visual" aria-hidden="true" />
                    <span className="session-copy">
                      <strong>{sesi.judul}</strong>
                      <span>{sesi.pengampu}{sesi.kelas_peserta ? ` · ${sesi.kelas_peserta}` : ""}</span>
                    </span>
                    <span className="session-time">{waktuWib(sesi.mulai)} – {jamWib(sesi.selesai)}</span>
                    <span className="session-type">{sesi.jenis === "kuliah" ? "Kuliah" : "Kegiatan"}</span>
                  </label>
                ))}
              </div>
            )}

            <div className={`manual-session${modeManual ? " manual-session-active" : ""}`}>
              <label className="manual-toggle">
                <input type="checkbox" checked={modeManual} onChange={(event) => toggleModeManual(event.target.checked)} />
                <span className="checkmark-visual" aria-hidden="true" />
                <span><strong>Tidak terjadwal (sesi manual)</strong><small>Untuk kelas pengganti atau kegiatan tanpa jadwal.</small></span>
              </label>
              {modeManual && (
                <div className="manual-fields">
                  <div className="field-group">
                    <label htmlFor="manual-mulai">Jam mulai <span className="required-label">WIB</span></label>
                    <input id="manual-mulai" type="datetime-local" value={mulaiManual} onChange={(event) => setMulaiManual(event.target.value)} required />
                  </div>
                  <div className="field-group">
                    <label htmlFor="manual-selesai">Jam selesai <span className="required-label">WIB</span></label>
                    <input id="manual-selesai" type="datetime-local" value={selesaiManual} onChange={(event) => setSelesaiManual(event.target.value)} required />
                  </div>
                  <div className="field-group manual-description-field">
                    <label htmlFor="manual-keterangan">Keterangan <span className="required-label">Wajib diisi</span></label>
                    <input id="manual-keterangan" type="text" value={keteranganManual} onChange={(event) => setKeteranganManual(event.target.value)} maxLength={200} placeholder="Contoh: Kelas pengganti dosen X" required />
                  </div>
                </div>
              )}
            </div>
          </section>

          <section className="form-panel borrower-panel" aria-labelledby="borrower-title">
            <div className="section-heading-row">
              <div><p className="eyebrow">DETAIL PEMINJAM</p><h2 id="borrower-title">Siapa yang membawa paket?</h2></div>
            </div>
            <div className="borrower-fields">
              <div className="field-group">
                <label htmlFor="peminjam">NPM atau nama peminjam <span className="required-label">Wajib diisi</span></label>
                <input id="peminjam" type="text" value={peminjam} onChange={(event) => setPeminjam(event.target.value)} maxLength={120} placeholder="Contoh: 2101234 atau Nama Dosen" required />
              </div>
              <div className="field-group">
                <label htmlFor="catatan-ambil">Catatan{itemsTidakDibawa.length > 0 && <span className="required-label">Wajib diisi</span>}</label>
                <textarea id="catatan-ambil" value={catatan} onChange={(event) => setCatatan(event.target.value)} maxLength={500} rows={3} placeholder="Tambahkan keterangan bila ada barang yang tidak dibawa." required={itemsTidakDibawa.length > 0} />
                <span className="field-help">Maksimal 500 karakter.</span>
              </div>
            </div>
            {(pesanForm || (menyimpan && "Menyimpan peminjaman…")) && (
              <p className={`inline-message${pesanForm ? " inline-message-error" : ""}`} aria-live="polite">{pesanForm || "Menyimpan peminjaman…"}</p>
            )}
            <div className="form-actions">
              <span className="form-action-hint">Periksa kembali barang dan sesi sebelum menyimpan.</span>
              <button className="button button-primary review-button" type="submit" disabled={menyimpan}>
                Tinjau peminjaman <span aria-hidden="true">→</span>
              </button>
            </div>
          </section>
        </form>
      )}
    </div>
  );
}

function jamWib(value) {
  return new Intl.DateTimeFormat("id-ID", {
    timeZone: "Asia/Jakarta",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

function RingkasanRuangan({ ruangan }) {
  return (
    <section className="room-summary" aria-labelledby="room-name">
      <div className="room-summary-main">
        <div className="room-symbol"><Icon name="room" size={24} /></div>
        <div className="room-title-group">
          <span className="eyebrow">Ruangan terpilih</span>
          <h2 id="room-name">{ruangan.nama}</h2>
          {ruangan.gedung && <p>Gedung {ruangan.gedung}</p>}
        </div>
        <span className={`status-badge status-${statusClass(ruangan.status)}`}>{ruangan.status}</span>
      </div>
      <div className="room-facts">
        {ruangan.kapasitas != null && <div><span>Kapasitas</span><strong>{ruangan.kapasitas} orang</strong></div>}
        {ruangan.jenis_ac && <div><span>Pendingin</span><strong>{ruangan.jenis_ac}</strong></div>}
        {ruangan.perangkat_tayang && <div><span>Perangkat tayang</span><strong>{ruangan.perangkat_tayang}</strong></div>}
      </div>
    </section>
  );
}

function PeminjamanAktif({ ruangan }) {
  const aktif = ruangan.peminjaman_aktif;
  return (
    <section className={`active-loan-panel${ruangan.status === "Belum Kembali" ? " active-loan-overdue" : ""}`} role="status">
      <div className="active-loan-heading">
        <span className="active-loan-symbol"><Icon name="box" /></span>
        <div><p className="eyebrow">PAKET SEDANG DIPINJAM</p><h2>{ruangan.status}</h2></div>
      </div>
      <dl className="active-loan-details">
        <div><dt>Peminjam</dt><dd>{aktif.peminjam}</dd></div>
        <div><dt>Diambil</dt><dd>{waktuWib(aktif.diambil_pada)}</dd></div>
        <div><dt>Batas sesi</dt><dd>{waktuWib(aktif.batas_belum_kembali)}</dd></div>
        <div><dt>Dicatat oleh</dt><dd>{aktif.petugas_ambil}</dd></div>
      </dl>
      {aktif.sesi?.length > 0 && (
        <div className="active-session-list">
          <span>Sesi aktif</span>
          {aktif.sesi.map((sesi) => <span className="session-chip" key={sesi.id}>{sesi.judul} · {jamWib(sesi.mulai)}–{jamWib(sesi.selesai)}</span>)}
        </div>
      )}
      <div className="active-loan-actions">
        <Link className="button button-secondary" to={`/peminjaman/${aktif.id}`}>Lihat peminjaman</Link>
        <Link className="button button-primary" to={`/kembali?id=${aktif.id}`}>Kembalikan</Link>
        <Link className="button button-secondary" to={`/serah-terima?id=${aktif.id}`}>Serah terima</Link>
      </div>
      <p className="active-loan-footnote">Form ambil tidak tersedia selama peminjaman ini masih aktif.</p>
    </section>
  );
}

function statusClass(status) {
  return {
    Tersedia: "available",
    Dipinjam: "borrowed",
    "Belum Kembali": "overdue",
    "Dititip Security": "security",
  }[status] || "available";
}
