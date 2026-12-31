import { useState } from "react";
import { EntryDialog, type EntryDefaults } from "./EntryDialog";
import { Icon } from "./Icon";

interface Props {
  month: string;
  label: string;
  defaults?: EntryDefaults;
  className?: string;
}

/** Button that opens the form of a new entry, with some fields already filled in. */
export function AddEntry({ month, label, defaults, className }: Props) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button className={className} onClick={() => setOpen(true)}>
        <Icon name="plus" />
        {label}
      </button>
      {open && <EntryDialog month={month} defaults={defaults} onClose={() => setOpen(false)} />}
    </>
  );
}
