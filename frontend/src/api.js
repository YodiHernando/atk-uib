const API_BASE = "/api";

export class ApiError extends Error {
  constructor(message, { kodeError = "INTERNAL_ERROR", status = 500 } = {}) {
    super(message);
    this.name = "ApiError";
    this.kodeError = kodeError;
    this.status = status;
  }
}

async function request(path, { method = "GET", body, requiresAuth = false } = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      credentials: "include",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(
      "Tidak dapat terhubung ke server lokal. Pastikan backend berjalan.",
      { kodeError: "SERVER_TIDAK_TERHUBUNG", status: 0 },
    );
  }

  const contentType = response.headers.get("content-type") || "";
  const result = contentType.includes("application/json")
    ? await response.json()
    : null;

  if (!response.ok) {
    if (requiresAuth && response.status === 401) {
      window.dispatchEvent(new CustomEvent("atk:sesi-berakhir"));
    }
    throw new ApiError(result?.pesan || "Permintaan tidak dapat diproses.", {
      kodeError: result?.kode_error || "INTERNAL_ERROR",
      status: response.status,
    });
  }
  return result;
}

export const api = {
  authStatus: () => request("/auth/status"),
  setup: (data) => request("/auth/setup", { method: "POST", body: data }),
  login: (data) => request("/auth/login", { method: "POST", body: data }),
  logout: () => request("/auth/logout", { method: "POST", requiresAuth: true }),
  me: ({ requiresAuth = true } = {}) =>
    request("/auth/me", { requiresAuth }),
  cariRuangan: (kode) =>
    request(`/ruangan/cari?kode=${encodeURIComponent(kode)}`, { requiresAuth: true }),
  ambil: (data) =>
    request("/ambil", { method: "POST", body: data, requiresAuth: true }),
  detailPeminjaman: (id) => request(`/peminjaman/${id}`, { requiresAuth: true }),
  kembali: (id, data) => request(`/peminjaman/${id}/kembali`, { method: "POST", body: data, requiresAuth: true }),
  serahTerima: (id, data) => request(`/peminjaman/${id}/serah-terima`, { method: "POST", body: data, requiresAuth: true }),
  koreksi: (id, data) => request(`/peminjaman/${id}/koreksi`, { method: "POST", body: data, requiresAuth: true }),
  hilang: (id, data) => request(`/peminjaman/${id}/hilang`, { method: "POST", body: data, requiresAuth: true }),
  tambahSesi: (id, data) => request(`/peminjaman/${id}/tambah-sesi`, { method: "POST", body: data, requiresAuth: true }),
  batalkanSesi: (id, data) => request(`/peminjaman/${id}/batalkan-sesi`, { method: "POST", body: data, requiresAuth: true }),
  daftarAktif: () => request("/peminjaman/aktif", { requiresAuth: true }),
  daftarTitipan: () => request("/titipan", { requiresAuth: true }),
  terimaTitipan: (id) => request(`/titipan/${id}/diterima-baak`, { method: "POST", body: { sudah_diperiksa: true }, requiresAuth: true }),
  riwayatRuangan: (kode) => request(`/riwayat?kode=${encodeURIComponent(kode)}`, { requiresAuth: true }),
  jadwal: (tanggal) => request(`/jadwal${tanggal ? `?tanggal=${encodeURIComponent(tanggal)}` : ""}`, { requiresAuth: true }),
  async unduhLaporan(mulai, sampai) {
    let response;
    try {
      response = await fetch(`${API_BASE}/laporan.csv?mulai=${encodeURIComponent(mulai)}&sampai=${encodeURIComponent(sampai)}`, { credentials: "include" });
    } catch {
      throw new ApiError("Tidak dapat terhubung ke server lokal.", { kodeError: "SERVER_TIDAK_TERHUBUNG", status: 0 });
    }
    if (!response.ok) {
      const result = await response.json().catch(() => null);
      if (response.status === 401) window.dispatchEvent(new CustomEvent("atk:sesi-berakhir"));
      throw new ApiError(result?.pesan || "Laporan tidak dapat diunduh.", { kodeError: result?.kode_error || "INTERNAL_ERROR", status: response.status });
    }
    return { blob: await response.blob(), filename: response.headers.get("content-disposition")?.match(/filename="?([^";]+)"?/)?.[1] || "laporan-atk.csv" };
  },
  ubahPeminjaman: (id, data) => request(`/peminjaman/${id}`, { method: "PUT", body: data, requiresAuth: true }),
  hapusPeminjamanPermanen: (id, alasan) => request(`/peminjaman/${id}`, { method: "DELETE", body: { alasan }, requiresAuth: true }),
  tandaiNoClass: (id) => request(`/jadwal/${id}/no-class`, { method: "POST", body: {}, requiresAuth: true }),
  daftarRuanganPengelolaan: () => request("/pengelolaan/ruangan", { requiresAuth: true }),
  tambahRuangan: (data) => request("/pengelolaan/ruangan", { method: "POST", body: data, requiresAuth: true }),
  ubahRuangan: (kode, data) => request(`/pengelolaan/ruangan/${encodeURIComponent(kode)}`, { method: "PUT", body: data, requiresAuth: true }),
  arsipRuangan: (kode) => request(`/pengelolaan/ruangan/${encodeURIComponent(kode)}`, { method: "DELETE", requiresAuth: true }),
  daftarInventarisPengelolaan: (kode) => request(`/pengelolaan/ruangan/${encodeURIComponent(kode)}/inventaris`, { requiresAuth: true }),
  tambahInventaris: (kode, data) => request(`/pengelolaan/ruangan/${encodeURIComponent(kode)}/inventaris`, { method: "POST", body: data, requiresAuth: true }),
  ubahInventaris: (kode, id, data) => request(`/pengelolaan/ruangan/${encodeURIComponent(kode)}/inventaris/${id}`, { method: "PUT", body: data, requiresAuth: true }),
  arsipInventaris: (kode, id) => request(`/pengelolaan/ruangan/${encodeURIComponent(kode)}/inventaris/${id}`, { method: "DELETE", requiresAuth: true }),
  imporCSV: (jenis, data) => request(`/pengelolaan/csv/${encodeURIComponent(jenis)}`, { method: "POST", body: data, requiresAuth: true }),
};
