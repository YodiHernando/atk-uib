import { Icon } from "./Icons";

export function RoomSearchInput({
  id,
  value,
  onChange,
  inputRef,
  ariaDescribedBy,
  placeholder = "Contoh: A408",
  maxLength = 40,
  required = true,
}) {
  return (
    <div className="room-search-input-wrap">
      <Icon name="search" />
      <input
        id={id}
        ref={inputRef}
        type="search"
        value={value}
        onChange={onChange}
        placeholder={placeholder}
        autoComplete="off"
        maxLength={maxLength}
        aria-describedby={ariaDescribedBy}
        required={required}
      />
    </div>
  );
}
