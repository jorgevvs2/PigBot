import { expect, test } from "vitest";
import { ICON_NAMES, ICON_PATHS } from "./icons";

const files = Object.keys(import.meta.glob("../assets/icones/*.svg"));

test("the names are exactly the files, and each one has a drawing", () => {
  const names = files.map((file) => file.replace(/^.*\/|\.svg$/g, ""));
  expect([...ICON_NAMES].sort()).toEqual(names.sort());
  for (const name of ICON_NAMES) expect(ICON_PATHS[name], name).toMatch(/^m/i);
});

test("every icon that the server sends exists (app/domain/year.py)", () => {
  const sent = "energia agua internet academia tv casa mercado transporte lazer pets saude";
  for (const name of `${sent} pontos trabalho vale`.split(" ")) expect(ICON_NAMES).toContain(name);
});
