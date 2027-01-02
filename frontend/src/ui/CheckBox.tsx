/** The drawing of a box. It comes right after its input, which is hidden. */
export function CheckBox() {
  return (
    <span className="check-box">
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M5 12.5l4.5 4.5L19 7.5" />
      </svg>
    </span>
  );
}
