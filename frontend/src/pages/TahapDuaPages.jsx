import { useEffect, useState } from "react";
import { api } from "../api";
import { dasarAlert, konfirmasiAksi, tampilkanError, tampilkanHasil } from "../components/alerts";

const blankRoom = { kode_ruangan: "", nama: "", gedung: "", jenis: "Ruangan Biasa", kapasitas: "", jenis_ac: "", perangkat_tayang: "" };

function PageHeader({ eyebrow, title }) { return <div className="page-heading"><div><span className="eyebrow">{eyebrow}</span><h1>{title}</h1></div></div>; }
function Field({ label, children }) { return <label className="field-label">{label}{children}</label>; }

export function PengelolaanPage() {
  const [rooms, setRooms] = useState([]), [selected, setSelected] = useState(null), [items, setItems] = useState([]);
  const [roomForm, setRoomForm] = useState(blankRoom), [editingCode, setEditingCode] = useState(null);
  const [itemForm, setItemForm] = useState({ nama: "", jumlah: "1" }), [editingItem, setEditingItem] = useState(null);
  const [busy, setBusy] = useState(false), [fileType, setFileType] = useState("ruangan");
  async function loadRooms() { try { setRooms((await api.daftarRuanganPengelolaan()).ruangan); } catch (e) { await tampilkanError(e.message); } }
  useEffect(() => { loadRooms(); }, []);
  async function openRoom(room) { setSelected(room); setEditingCode(null); setRoomForm(blankRoom); setItemForm({ nama: "", jumlah: "1" }); setEditingItem(null); try { setItems((await api.daftarInventarisPengelolaan(room.kode_ruangan)).inventaris); } catch (e) { await tampilkanError(e.message); } }
  async function saveRoom(e) {
    e.preventDefault(); setBusy(true);
    const oldCode = editingCode;
    const payload = { ...roomForm, kapasitas: roomForm.kapasitas ? Number(roomForm.kapasitas) : null, jenis_ac: roomForm.jenis_ac || null, perangkat_tayang: roomForm.perangkat_tayang || null };
    try { const result = await konfirmasiAksi({ title: editingCode ? "Simpan perubahan ruangan?" : "Tambah ruangan?", ringkasan: `${payload.kode_ruangan} · ${payload.nama}`, labelSimpan: "Simpan ruangan", simpan: () => editingCode ? api.ubahRuangan(editingCode, payload) : api.tambahRuangan(payload) }); if (!result.isConfirmed) return; await tampilkanHasil({ title: "Data ruangan tersimpan", text: payload.kode_ruangan }); if (oldCode && selected?.kode_ruangan === oldCode) { const updated = { ...selected, ...payload }; setSelected(updated); setItems((await api.daftarInventarisPengelolaan(payload.kode_ruangan)).inventaris); } setRoomForm(blankRoom); setEditingCode(null); await loadRooms(); }
    catch (e2) { await tampilkanError(e2.message); } finally { setBusy(false); }
  }
  function editRoom(room) { setSelected(room); setEditingCode(room.kode_ruangan); setRoomForm({ kode_ruangan: room.kode_ruangan, nama: room.nama, gedung: room.gedung, jenis: room.jenis, kapasitas: room.kapasitas ?? "", jenis_ac: room.jenis_ac || "", perangkat_tayang: room.perangkat_tayang || "" }); }
  async function archiveRoom(room) {
    const result = await konfirmasiAksi({ title: "Arsipkan ruangan?", ringkasan: `${room.kode_ruangan} tidak lagi muncul pada pencarian transaksi. Histori dan inventaris dipertahankan.`, labelSimpan: "Arsipkan", simpan: () => api.arsipRuangan(room.kode_ruangan) });
    if (result.isConfirmed) { await tampilkanHasil({ title: "Ruangan diarsipkan", text: room.kode_ruangan }); await loadRooms(); }
  }
  async function saveItem(e) {
    e.preventDefault(); if (!selected) return; setBusy(true);
    try { const payload = { nama: itemForm.nama.trim(), jumlah: Number(itemForm.jumlah) }; const result = await konfirmasiAksi({ title: editingItem ? "Simpan perubahan inventaris?" : "Tambah item inventaris?", ringkasan: `${selected.kode_ruangan} · ${payload.nama} · jumlah ${payload.jumlah}`, labelSimpan: "Simpan inventaris", simpan: () => editingItem ? api.ubahInventaris(selected.kode_ruangan, editingItem.id, payload) : api.tambahInventaris(selected.kode_ruangan, payload) }); if (!result.isConfirmed) return; await tampilkanHasil({ title: "Inventaris tersimpan", text: payload.nama }); setItemForm({ nama: "", jumlah: "1" }); setEditingItem(null); await openRoom(selected); await loadRooms(); }
    catch (e2) { await tampilkanError(e2.message); } finally { setBusy(false); }
  }
  async function archiveItem(item) {
    const result = await konfirmasiAksi({ title: "Arsipkan item?", ringkasan: `${item.nama} tidak ditawarkan pada transaksi berikutnya. Riwayat checklist tetap tersimpan.`, labelSimpan: "Arsipkan item", simpan: () => api.arsipInventaris(selected.kode_ruangan, item.id) });
    if (result.isConfirmed) { await tampilkanHasil({ title: "Item diarsipkan", text: item.nama }); await openRoom(selected); await loadRooms(); }
  }
  async function importFile(e) {
    const file = e.target.files?.[0]; if (!file) return; setBusy(true);
    try { const body = { nama_file: file.name, isi: await file.text() }; const confirmation = await konfirmasiAksi({ title: "Terapkan pembaruan CSV?", ringkasan: `${file.name}. Semua baris akan divalidasi dan diterapkan dalam satu transaksi.`, labelSimpan: "Terapkan CSV", simpan: () => api.imporCSV(fileType, body) }); if (!confirmation.isConfirmed || !confirmation.value) return; await tampilkanHasil({ title: "CSV diperbarui", text: confirmation.value.pesan }); await loadRooms(); if (selected) await openRoom(selected); }
    catch (err) { await tampilkanError(err.message); } finally { setBusy(false); e.target.value = ""; }
  }
  const activeFiles = { ruangan: "ruangan.csv", inventaris: "item_inventaris.csv", jadwal_kuliah: "jadwal_kuliah.csv", kegiatan: "kegiatan.csv" };

  return <div className="page-stack"><PageHeader eyebrow="DATA MASTER" title="Pengelolaan"/><section className="data-panel"><h2>Tambah ruangan</h2><form className="form-grid" onSubmit={saveRoom}>{[["Kode ruangan","kode_ruangan"],["Nama ruangan","nama"],["Gedung","gedung"],["Jenis ruangan","jenis"],["Kapasitas","kapasitas"],["Jenis AC","jenis_ac"],["Perangkat tayang","perangkat_tayang"]].map(([label,key]) => <Field label={label} key={key}><input className="text-input" type={key === "kapasitas" ? "number" : "text"} min={key === "kapasitas" ? 1 : undefined} value={roomForm[key]} onChange={(e) => setRoomForm({ ...roomForm, [key]: e.target.value })} required={["kode_ruangan","nama","gedung","jenis"].includes(key)}/></Field>)}<div className="form-actions"><button className="button button-primary" disabled={busy}>{editingCode ? "Simpan perubahan ruangan" : "Tambah ruangan"}</button>{editingCode && <button type="button" className="button button-secondary" onClick={() => { setEditingCode(null); setRoomForm(blankRoom); }}>Batal ubah</button>}</div></form></section>
    <section className="data-panel"><div className="panel-title-row"><h2>Ruangan terdaftar</h2><button className="button button-secondary" onClick={loadRooms}>Muat ulang</button></div><div className="table-scroll"><table className="data-table"><thead><tr><th>Kode</th><th>Nama</th><th>Gedung</th><th>Inventaris</th><th>Status</th><th>Aksi</th></tr></thead><tbody>{rooms.map((r) => <tr key={r.kode_cari}><td><button className="text-link" onClick={() => openRoom(r)}>{r.kode_ruangan}</button></td><td>{r.nama}</td><td>{r.gedung}</td><td>{r.jumlah_inventaris}</td><td>{r.aktif ? "Aktif" : "Diarsipkan"}</td><td><div className="action-row"><button className="button button-secondary button-small" onClick={() => editRoom(r)}>Ubah</button>{r.aktif && <button className="button button-danger button-small" onClick={() => archiveRoom(r)}>Arsip</button>}</div></td></tr>)}</tbody></table></div></section>
    {selected && <section className="data-panel"><div className="panel-title-row"><h2>Inventaris · {selected.kode_ruangan}</h2><button className="button button-secondary" onClick={() => setSelected(null)}>Tutup</button></div><form className="search-inline" onSubmit={saveItem}><Field label="Nama item"><input className="text-input" value={itemForm.nama} onChange={(e) => setItemForm({ ...itemForm, nama: e.target.value })} required maxLength={120}/></Field><Field label="Jumlah"><input className="text-input" type="number" min="0" value={itemForm.jumlah} onChange={(e) => setItemForm({ ...itemForm, jumlah: e.target.value })} required/></Field><button className="button button-primary" disabled={!selected.aktif || busy}>{editingItem ? "Simpan item" : "Tambah item"}</button>{editingItem && <button type="button" className="button button-secondary" onClick={() => { setEditingItem(null); setItemForm({ nama: "", jumlah: "1" }); }}>Batal</button>}</form><div className="table-scroll"><table className="data-table"><thead><tr><th>Nama</th><th>Jumlah</th><th>Status</th><th>Aksi</th></tr></thead><tbody>{items.map((i) => <tr key={i.id}><td>{i.nama}</td><td>{i.jumlah}</td><td>{i.aktif ? "Aktif" : "Diarsipkan"}</td><td><div className="action-row"><button className="button button-secondary button-small" onClick={() => { setEditingItem(i); setItemForm({ nama: i.nama, jumlah: String(i.jumlah) }); }}>Ubah</button>{i.aktif && <button className="button button-danger button-small" onClick={() => archiveItem(i)}>Arsip</button>}</div></td></tr>)}</tbody></table></div></section>}
    <section className="data-panel"><h2>Pembaruan CSV</h2><p>CSV diterapkan sebagai pembaruan atomik; transaksi dan snapshot sesi yang sudah tercatat tetap disimpan.</p><div className="search-inline"><Field label="Jenis data"><select className="text-input" value={fileType} onChange={(e) => setFileType(e.target.value)}>{Object.entries(activeFiles).map(([value,label]) => <option value={value} key={value}>{label}</option>)}</select></Field><Field label={`Pilih ${activeFiles[fileType]}`}><input className="text-input" type="file" accept=".csv,text/csv" onChange={importFile} disabled={busy}/></Field></div></section>
  </div>;
}
