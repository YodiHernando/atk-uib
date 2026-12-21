import { useState } from "react";

import { api } from "../api";
import { tampilkanError, tampilkanHasil } from "../components/alerts";
import { ThemeToggle } from "../components/ThemeToggle";

export function LoginPage({ perluSetup, onAuthenticated, onSetupSelesai, theme, onToggleTheme }) {
  const [modeSetup, setModeSetup] = useState(perluSetup);
  const [username, setUsername] = useState("");
  const [nama, setNama] = useState("");
  const [password, setPassword] = useState("");
  const [sedangMengirim, setSedangMengirim] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setSedangMengirim(true);
    try {
      if (modeSetup) {
        await api.setup({ username: username.trim(), nama: nama.trim(), password });
        await tampilkanHasil({
          title: "Akun petugas berhasil dibuat",
          text: "Silakan login menggunakan akun yang baru dibuat.",
        });
        setModeSetup(false);
        setPassword("");
        onSetupSelesai();
        return;
      }

      const hasil = await api.login({ username: username.trim(), password });
      await tampilkanHasil({
        title: "Login berhasil",
        text: `Selamat bertugas, ${hasil.petugas.nama}.`,
      });
      onAuthenticated(hasil.petugas);
    } catch (error) {
      await tampilkanError(error.message);
    } finally {
      setSedangMengirim(false);
    }
  }

  return (
    <main className="login-page">
      <section className="login-story" aria-label="Informasi ATK UIB">
        <div className="login-brand-lockup">
          <img className="brand-mark brand-mark-large brand-logo" src="/logo-uib.png" alt="Logo Universitas Internasional Batam" />
          <div><strong>ATK UIB</strong></div>
        </div>
        <div className="login-story-copy">
          <p className="eyebrow eyebrow-light">BIRO ADMINISTRASI AKADEMIK</p>
          <h1>Pencatatan yang rapi, setiap ruang terpantau.</h1>
          <p>Kelola peminjaman paket ATK kelas dengan cepat dan telusuri riwayatnya saat dibutuhkan.</p>
        </div>
        <div className="login-story-footer">
          <span className="story-rule" />
          <span>Universitas Internasional Batam</span>
        </div>
      </section>

      <section className="login-form-panel">
        <div className="login-theme-toggle"><ThemeToggle theme={theme} onToggle={onToggleTheme} /></div>
        <div className="login-form-wrap">
          <div className="login-mobile-brand">
            <img className="brand-mark brand-logo" src="/logo-uib.png" alt="Logo Universitas Internasional Batam" />
            <strong>ATK UIB</strong>
          </div>
          <p className="eyebrow">AKSES PETUGAS</p>
          <h2>{modeSetup ? "Buat akun petugas" : "Selamat datang kembali"}</h2>
          <p className="login-intro">
            {modeSetup
              ? "Buat akun pertama untuk mulai menggunakan aplikasi ATK UIB."
              : "Masuk untuk melanjutkan pencatatan peminjaman ATK."}
          </p>

          <form className="form-stack login-form" onSubmit={handleSubmit}>
            {modeSetup && (
              <div className="field-group">
                <label htmlFor="nama-petugas">Nama petugas</label>
                <input
                  id="nama-petugas"
                  name="nama"
                  type="text"
                  autoComplete="name"
                  value={nama}
                  onChange={(event) => setNama(event.target.value)}
                  maxLength={100}
                  required
                />
              </div>
            )}
            <div className="field-group">
              <label htmlFor="username">Username</label>
              <input
                id="username"
                name="username"
                type="text"
                autoComplete="username"
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                minLength={modeSetup ? 3 : 1}
                maxLength={50}
                required
                autoFocus
              />
            </div>
            <div className="field-group">
              <label htmlFor="password">Password</label>
              <input
                id="password"
                name="password"
                type="password"
                autoComplete={modeSetup ? "new-password" : "current-password"}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                minLength={modeSetup ? 8 : 1}
                maxLength={256}
                required
              />
              {modeSetup && <span className="field-help">Gunakan minimal 8 karakter.</span>}
            </div>
            <button className="button button-primary login-submit" type="submit" disabled={sedangMengirim}>
              {sedangMengirim ? "Memproses…" : modeSetup ? "Buat akun" : "Login"}
            </button>
          </form>
          <p className="login-security-note"><span aria-hidden="true" /> Akses hanya untuk petugas BAAK.</p>
        </div>
        <footer className="login-footer">ATK UIB <span>•</span> Zona waktu Asia/Jakarta</footer>
      </section>
    </main>
  );
}
