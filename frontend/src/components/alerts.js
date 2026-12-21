import Swal from "sweetalert2";

const warna = (nama, fallback) =>
  getComputedStyle(document.documentElement).getPropertyValue(nama).trim() || fallback;

export function dasarAlert() {
  return {
    buttonsStyling: true,
    confirmButtonColor: warna("--color-alert-confirm", "#2a3955"),
    cancelButtonColor: warna("--color-alert-cancel", "#69727d"),
    customClass: {
      popup: "atk-alert-popup",
      title: "atk-alert-title",
      htmlContainer: "atk-alert-content",
      input: "atk-alert-input",
      confirmButton: "atk-alert-confirm",
      cancelButton: "atk-alert-cancel",
    },
  };
}

export function tampilkanHasil({ icon = "success", title, text }) {
  return Swal.fire({ ...dasarAlert(), icon, title, text, confirmButtonText: "Tutup" });
}

export function tampilkanError(pesan) {
  return Swal.fire({
    ...dasarAlert(),
    icon: "error",
    title: "Tidak dapat melanjutkan",
    text: pesan,
    confirmButtonText: "Tutup",
  });
}

export function konfirmasiAksi({ title, ringkasan, simpan, labelSimpan = "Simpan" }) {
  return Swal.fire({
    ...dasarAlert(),
    icon: "question",
    title,
    text: ringkasan,
    showCancelButton: true,
    confirmButtonText: labelSimpan,
    cancelButtonText: "Batal",
    reverseButtons: true,
    showLoaderOnConfirm: true,
    allowOutsideClick: () => !Swal.isLoading(),
    preConfirm: async () => {
      const button = Swal.getConfirmButton();
      if (button) button.textContent = "Menyimpan...";
      try {
        return await simpan();
      } catch (error) {
        Swal.showValidationMessage(error.message);
        if (button) button.textContent = labelSimpan;
        return false;
      }
    },
  });
}

export function mintaAlasan({ title, text, label, placeholder, confirmButtonText }) {
  return Swal.fire({
    ...dasarAlert(),
    icon: "warning",
    title,
    text,
    input: "text",
    inputLabel: label,
    inputPlaceholder: placeholder,
    inputAttributes: { maxlength: 500, autocomplete: "off" },
    showCancelButton: true,
    confirmButtonText,
    cancelButtonText: "Batal",
    reverseButtons: true,
    inputValidator: (value) => value.trim() ? undefined : "Alasan wajib diisi.",
    didOpen: () => {
      const input = Swal.getInput();
      const button = Swal.getConfirmButton();
      if (!input || !button) return;
      const sinkronkanTombol = () => { button.disabled = !input.value.trim(); };
      input.addEventListener("input", sinkronkanTombol);
      sinkronkanTombol();
    },
  });
}

export async function konfirmasiLogout() {
  return Swal.fire({
    ...dasarAlert(),
    icon: "question",
    title: "Keluar dari aplikasi?",
    text: "Sesi login akan diakhiri.",
    showCancelButton: true,
    confirmButtonText: "Logout",
    cancelButtonText: "Batal",
    reverseButtons: true,
  });
}

export function buatRingkasanAmbil({ kode, peminjam, barang, sesi, manual }) {
  const root = document.createElement("div");
  root.className = "alert-summary";

  const room = document.createElement("p");
  room.className = "alert-summary-room";
  room.textContent = kode;
  root.append(room);

  const borrower = document.createElement("p");
  borrower.textContent = `Peminjam: ${peminjam}`;
  root.append(borrower);

  const items = document.createElement("p");
  items.textContent = `Barang dibawa: ${barang.length ? barang.join(", ") : "Belum ada inventaris"}`;
  root.append(items);

  const selectedSessions = document.createElement("p");
  selectedSessions.textContent = manual
    ? `Sesi manual: ${manual}`
    : `Sesi: ${sesi.length ? sesi.join(", ") : "Belum dipilih"}`;
  root.append(selectedSessions);
  return root;
}

export async function konfirmasiAmbil({ summary, simpan }) {
  return Swal.fire({
    ...dasarAlert(),
    icon: "question",
    title: "Tinjau peminjaman",
    html: summary,
    showCancelButton: true,
    confirmButtonText: "Simpan peminjaman",
    cancelButtonText: "Batal",
    reverseButtons: true,
    showLoaderOnConfirm: true,
    allowOutsideClick: () => !Swal.isLoading(),
    preConfirm: async () => {
      const button = Swal.getConfirmButton();
      if (button) button.textContent = "Menyimpan…";
      try {
        return await simpan();
      } catch (error) {
        Swal.showValidationMessage(error.message);
        if (button) button.textContent = "Simpan peminjaman";
        return false;
      }
    },
  });
}
