import { useTheme } from "../theme";
import { Icon } from "../ui/Icon";

export function ThemeToggle() {
  const { dark, toggle } = useTheme();
  return (
    <button
      className="theme-toggle tap"
      aria-label={dark ? "Mudar para o modo claro" : "Mudar para o modo escuro"}
      onClick={(event) => toggle(event.currentTarget.getBoundingClientRect())}
    >
      <Icon name={dark ? "sol" : "lua"} />
    </button>
  );
}
