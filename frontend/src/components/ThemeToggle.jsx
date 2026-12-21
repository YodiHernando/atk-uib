import { Icon } from "./Icons";

export function ThemeToggle({ theme, onToggle }) {
  const menujuGelap = theme !== "dark";
  return (
    <button
      className="theme-toggle"
      type="button"
      aria-label={menujuGelap ? "Aktifkan mode gelap" : "Aktifkan mode terang"}
      aria-pressed={theme === "dark"}
      title={menujuGelap ? "Aktifkan mode gelap" : "Aktifkan mode terang"}
      onClick={onToggle}
    >
      <Icon name={menujuGelap ? "moon" : "sun"} size={18} />
      <span>{menujuGelap ? "Mode gelap" : "Mode terang"}</span>
    </button>
  );
}
