import { afterEach, beforeEach, expect, test, vi } from "vitest";
import page from "../index.html?raw";
import tokens from "./styles/tokens.css?raw";

const inline = /<script>([\s\S]*?)<\/script>/.exec(page)![1]!;
const origin = {} as DOMRect;
const blocked = {
  getItem: () => {
    throw new Error("blocked");
  },
  setItem: () => {
    throw new Error("blocked");
  },
};

let device: { matches: boolean; change: (dark: boolean) => void };
let root: { dataset: Record<string, string> };
let bar: { content: string };

/** What a new load of the page does: the script of index.html, and then the site. */
async function load() {
  root = { dataset: {} };
  bar = { content: "" };
  const listeners: (() => void)[] = [];
  device = {
    matches: device.matches,
    change(dark) {
      device.matches = dark;
      listeners.forEach((listener) => listener());
    },
  };
  vi.stubGlobal("matchMedia", () => ({
    get matches() {
      return device.matches;
    },
    addEventListener: (_: string, listener: () => void) => listeners.push(listener),
  }));
  vi.stubGlobal("document", { documentElement: root, querySelector: () => bar });
  new Function(inline)();
  const painted = { tema: root.dataset.tema, bar: bar.content };
  vi.resetModules();
  const theme = await import("./theme");
  theme.startTheme();
  expect({ tema: root.dataset.tema, bar: bar.content }).toEqual(painted);
  return theme;
}

beforeEach(() => {
  const saved = new Map<string, string>();
  device = { matches: false, change: () => undefined };
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => saved.get(key) ?? null,
    setItem: (key: string, value: string) => saved.set(key, value),
  });
});
afterEach(() => vi.unstubAllGlobals());

test("without a choice, follows the device, also while the page is open", async () => {
  device.matches = true;
  await load();
  expect(root.dataset.tema).toBe("escuro");
  expect(bar.content).toBe("#0b2a2c");
  device.change(false);
  expect(root.dataset.tema).toBe("claro");
  expect(bar.content).toBe("#e9f6f7");
});

test("the theme survives a reload, and the device no longer changes it", async () => {
  (await load()).toggleTheme(origin);
  expect(root.dataset.tema).toBe("escuro");
  await load();
  expect(root.dataset.tema).toBe("escuro");
  device.change(true);
  device.change(false);
  expect(root.dataset.tema).toBe("escuro");
});

test("the browser bar has the color of the page in tokens.css", async () => {
  const [light, dark] = [...tokens.matchAll(/--pag: (#\w+)/g)].map((match) => match[1]);
  const { toggleTheme } = await load();
  expect(bar.content).toBe(light);
  toggleTheme(origin);
  expect(bar.content).toBe(dark);
});

test("blocked storage does not break it, and the choice lasts while the page is open", async () => {
  vi.stubGlobal("localStorage", blocked);
  const { toggleTheme } = await load();
  expect(root.dataset.tema).toBe("claro");
  toggleTheme(origin);
  device.change(false);
  expect(root.dataset.tema).toBe("escuro");
});
