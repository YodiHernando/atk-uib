import { useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";

import { api } from "../api";
import { tampilkanError, tampilkanHasil, konfirmasiLogout } from "./alerts";
import { Icon } from "./Icons";
import { ThemeToggle } from "./ThemeToggle";

function tanggalHariIni() {
  return new Intl.DateTimeFormat("id-ID", {
    timeZone: "Asia/Jakarta",
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  }).format(new Date());
}

export function Layout({ petugas, onLogout, theme, onToggleTheme, children }) {
  const [menuTerbuka, setMenuTerbuka] = useState(false);
  const [sedangLogout, setSedangLogout] = useState(false);
  const navigate = useNavigate();

  async function handleLogout() {
    const hasilKonfirmasi = await konfirmasiLogout();
    if (!hasilKonfirmasi.isConfirmed) return;
    setSedangLogout(true);
    try {
      await api.logout();
      await tampilkanHasil({ title: "Logout berhasil", text: "Sesi Anda sudah diakhiri." });
      onLogout();
      navigate("/login", { replace: true });
    } catch (error) {
      if (error.status !== 401) await tampilkanError(error.message);
    } finally {
      setSedangLogout(false);
    }
  }

  function closeMenu() {
    setMenuTerbuka(false);
  }

  return (
    <div className="app-shell">
      {menuTerbuka && (
        <button
          className="drawer-backdrop"
          aria-label="Tutup menu"
          onClick={closeMenu}
        />
      )}
      <aside className={`sidebar${menuTerbuka ? " sidebar-open" : ""}`}>
        <div className="brand-lockup">
          <img className="brand-mark brand-logo" src="/logo-uib.png" alt="Logo Universitas Internasional Batam" />
          <div>
            <strong>ATK UIB</strong>
            <span>Panel BAAK</span>
          </div>
          <button className="drawer-close icon-button" aria-label="Tutup menu" onClick={closeMenu}>
            <Icon name="close" />
          </button>
        </div>

        <div className="sidebar-section-label">OPERASIONAL HARIAN</div>
        <nav className="sidebar-nav" aria-label="Operasional harian">
          <NavLink to="/ambil" className={({ isActive }) => `nav-item${isActive ? " nav-item-active" : ""}`} onClick={closeMenu}>
            <Icon name="take" />
            <span>Ambil ATK</span>
          </NavLink>
          <NavLink to="/kembali" className={({ isActive }) => `nav-item${isActive ? " nav-item-active" : ""}`} onClick={closeMenu}><Icon name="return" /><span>Kembalikan ATK</span></NavLink>
          <NavLink to="/aktif" className={({ isActive }) => `nav-item${isActive ? " nav-item-active" : ""}`} onClick={closeMenu}><Icon name="active" /><span>ATK aktif</span></NavLink>
          <NavLink to="/titipan" className={({ isActive }) => `nav-item${isActive ? " nav-item-active" : ""}`} onClick={closeMenu}><Icon name="security" /><span>Titipan security</span></NavLink>
        </nav>

        <div className="sidebar-section-label">RIWAYAT & REFERENSI</div>
        <nav className="sidebar-nav" aria-label="Riwayat dan referensi">
          <NavLink to="/riwayat" className={({ isActive }) => `nav-item${isActive ? " nav-item-active" : ""}`} onClick={closeMenu}><Icon name="history" /><span>Riwayat</span></NavLink>
          <NavLink to="/jadwal" className={({ isActive }) => `nav-item${isActive ? " nav-item-active" : ""}`} onClick={closeMenu}><Icon name="calendar" /><span>Jadwal</span></NavLink>
          <NavLink to="/laporan" className={({ isActive }) => `nav-item${isActive ? " nav-item-active" : ""}`} onClick={closeMenu}><Icon name="report" /><span>Laporan</span></NavLink>
        </nav>

        <div className="sidebar-section-label">PENGELOLAAN DATA</div>
        <nav className="sidebar-nav" aria-label="Pengelolaan data">
          <NavLink to="/pengelolaan" className={({ isActive }) => `nav-item${isActive ? " nav-item-active" : ""}`} onClick={closeMenu}><Icon name="database" /><span>Ruangan & inventaris</span></NavLink>
        </nav>

        <div className="sidebar-note">
          <span className="sidebar-note-mark" aria-hidden="true" />
          <span>Input kode ruangan untuk memulai pencatatan.</span>
        </div>

        <div className="sidebar-account">
          <div className="avatar-mark" aria-hidden="true">{petugas.nama.slice(0, 1).toUpperCase()}</div>
          <div className="account-copy">
            <strong>{petugas.nama}</strong>
            <span>Petugas BAAK</span>
          </div>
          <button
            className="logout-button"
            onClick={handleLogout}
            disabled={sedangLogout}
            aria-label="Logout"
            title="Logout"
          >
            <Icon name="logout" />
          </button>
        </div>
      </aside>

      <div className="app-main">
        <header className="topbar">
          <button className="menu-open icon-button" aria-label="Buka menu" onClick={() => setMenuTerbuka(true)}>
            <Icon name="menu" />
          </button>
          <div className="topbar-title">Pencatatan peminjaman</div>
          <div className="topbar-tools">
            <ThemeToggle theme={theme} onToggle={onToggleTheme} />
            <div className="topbar-date">
              <span className="date-dot" aria-hidden="true" />
              <time>{tanggalHariIni()}</time>
              <span className="timezone-label">WIB</span>
            </div>
          </div>
        </header>
        <main className="main-content">{children}</main>
      </div>
    </div>
  );
}
