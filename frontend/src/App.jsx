import { useCallback, useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";

import { api } from "./api";
import { tampilkanError } from "./components/alerts";
import { Layout } from "./components/Layout";
import { AmbilPage } from "./pages/AmbilPage";
import { LoginPage } from "./pages/LoginPage";
import { AktifPage, JadwalPage, LaporanPage, RiwayatPage, TitipanPage } from "./pages/LaporanPages";
import { PengelolaanPage } from "./pages/TahapDuaPages";
import {
  DetailPeminjamanPage, HilangPage, KembaliPage, KoreksiPage, SerahTerimaPage,
} from "./pages/PeminjamanPages";

function AppRoutes() {
  const [theme, setTheme] = useState(() => {
    try { return window.localStorage.getItem("atk-uib-theme") === "dark" ? "dark" : "light"; }
    catch { return "light"; }
  });
  const [petugas, setPetugas] = useState(null);
  const [perluSetup, setPerluSetup] = useState(false);
  const [memuat, setMemuat] = useState(true);
  const [gagalMemuat, setGagalMemuat] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try { window.localStorage.setItem("atk-uib-theme", theme); } catch { /* Preferensi tema tetap berlaku untuk sesi ini. */ }
  }, [theme]);

  const toggleTheme = useCallback(() => {
    setTheme((current) => current === "dark" ? "light" : "dark");
  }, []);

  const muatAutentikasi = useCallback(async () => {
    setMemuat(true);
    setGagalMemuat(false);
    try {
      const status = await api.authStatus();
      setPerluSetup(status.perlu_setup);
      if (status.perlu_setup) {
        setPetugas(null);
      } else {
        try {
          setPetugas(await api.me({ requiresAuth: false }));
        } catch (error) {
          if (error.status === 401) setPetugas(null);
          else throw error;
        }
      }
    } catch {
      setGagalMemuat(true);
    } finally {
      setMemuat(false);
    }
  }, []);

  useEffect(() => {
    muatAutentikasi();
  }, [muatAutentikasi]);

  useEffect(() => {
    async function handleSesiBerakhir() {
      setPetugas(null);
      if (location.pathname !== "/login") {
        await tampilkanError("Sesi Anda sudah berakhir. Silakan login kembali.");
        navigate("/login", { replace: true });
      }
    }
    window.addEventListener("atk:sesi-berakhir", handleSesiBerakhir);
    return () => window.removeEventListener("atk:sesi-berakhir", handleSesiBerakhir);
  }, [location.pathname, navigate]);

  if (memuat) {
    return <div className="app-loading" role="status"><span className="loading-spinner" />Memuat aplikasi…</div>;
  }

  if (gagalMemuat) {
    return (
      <div className="startup-error">
        <div className="startup-error-mark">ATK</div>
        <h1>Server belum dapat dihubungi</h1>
        <p>Pastikan backend lokal berjalan, lalu coba lagi.</p>
        <button className="button button-primary" onClick={muatAutentikasi}>Coba lagi</button>
      </div>
    );
  }

  function handleAuthenticated(nextPetugas) {
    setPerluSetup(false);
    setPetugas(nextPetugas);
    navigate("/ambil", { replace: true });
  }

  return (
    <Routes>
      <Route
        path="/login"
        element={petugas
          ? <Navigate to="/ambil" replace />
          : <LoginPage perluSetup={perluSetup} onAuthenticated={handleAuthenticated} onSetupSelesai={() => setPerluSetup(false)} theme={theme} onToggleTheme={toggleTheme} />}
      />
      <Route
        path="/ambil"
        element={petugas
          ? <Layout petugas={petugas} onLogout={() => setPetugas(null)} theme={theme} onToggleTheme={toggleTheme}><AmbilPage /></Layout>
          : <Navigate to="/login" replace state={{ from: location }} />}
      />
      <Route path="/kembali" element={petugas ? <Layout petugas={petugas} onLogout={() => setPetugas(null)} theme={theme} onToggleTheme={toggleTheme}><KembaliPage /></Layout> : <Navigate to="/login" replace />} />
      <Route path="/serah-terima" element={petugas ? <Layout petugas={petugas} onLogout={() => setPetugas(null)} theme={theme} onToggleTheme={toggleTheme}><SerahTerimaPage /></Layout> : <Navigate to="/login" replace />} />
      <Route path="/koreksi" element={petugas ? <Layout petugas={petugas} onLogout={() => setPetugas(null)} theme={theme} onToggleTheme={toggleTheme}><KoreksiPage /></Layout> : <Navigate to="/login" replace />} />
      <Route path="/hilang" element={petugas ? <Layout petugas={petugas} onLogout={() => setPetugas(null)} theme={theme} onToggleTheme={toggleTheme}><HilangPage /></Layout> : <Navigate to="/login" replace />} />
      <Route path="/peminjaman/:id" element={petugas ? <Layout petugas={petugas} onLogout={() => setPetugas(null)} theme={theme} onToggleTheme={toggleTheme}><DetailPeminjamanPage /></Layout> : <Navigate to="/login" replace />} />
      <Route path="/aktif" element={petugas ? <Layout petugas={petugas} onLogout={() => setPetugas(null)} theme={theme} onToggleTheme={toggleTheme}><AktifPage /></Layout> : <Navigate to="/login" replace />} />
      <Route path="/riwayat" element={petugas ? <Layout petugas={petugas} onLogout={() => setPetugas(null)} theme={theme} onToggleTheme={toggleTheme}><RiwayatPage /></Layout> : <Navigate to="/login" replace />} />
      <Route path="/jadwal" element={petugas ? <Layout petugas={petugas} onLogout={() => setPetugas(null)} theme={theme} onToggleTheme={toggleTheme}><JadwalPage /></Layout> : <Navigate to="/login" replace />} />
      <Route path="/titipan" element={petugas ? <Layout petugas={petugas} onLogout={() => setPetugas(null)} theme={theme} onToggleTheme={toggleTheme}><TitipanPage /></Layout> : <Navigate to="/login" replace />} />
      <Route path="/laporan" element={petugas ? <Layout petugas={petugas} onLogout={() => setPetugas(null)} theme={theme} onToggleTheme={toggleTheme}><LaporanPage /></Layout> : <Navigate to="/login" replace />} />
      <Route path="/pengelolaan" element={petugas ? <Layout petugas={petugas} onLogout={() => setPetugas(null)} theme={theme} onToggleTheme={toggleTheme}><PengelolaanPage /></Layout> : <Navigate to="/login" replace />} />
      <Route path="/" element={<Navigate to={petugas ? "/ambil" : "/login"} replace />} />
      <Route path="*" element={<Navigate to={petugas ? "/ambil" : "/login"} replace />} />
    </Routes>
  );
}

export default function App() {
  return <BrowserRouter><AppRoutes /></BrowserRouter>;
}
