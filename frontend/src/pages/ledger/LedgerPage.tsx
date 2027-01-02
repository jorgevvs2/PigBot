import { useLayoutEffect, useRef, useState, type CSSProperties } from "react";
import { useNavigationType, useSearchParams } from "react-router";
import type { Card, MonthData } from "../../api";
import { nameOfCard } from "../../cards/view";
import { formatReais, nameOfMonth } from "../../format";
import { Scene } from "../../motion/Scene";
import { FiltersPanel } from "../../panels/FiltersPanel";
import { useOpenPanel } from "../../panels/PanelHost";
import { pathOf } from "../../routes";
import { Switch } from "../../ui/Chips";
import { EmptyState } from "../../ui/EmptyState";
import { Icon } from "../../ui/Icon";
import { MoneyText } from "../../ui/MoneyText";
import { MonthBar } from "../../ui/MonthBar";
import { Calendar } from "./Calendar";
import {
  cleared,
  countOf,
  dayTotals,
  itemsOf,
  KINDS,
  readFilters,
  STATES,
  TABS,
  toggled,
  VOUCHER,
  writeFilters,
  type Filters,
  type Tab,
} from "./filters";
import { LedgerList } from "./LedgerList";
import { creditOf } from "./texts";

type Mode = "calendario" | "lista";

interface Props {
  month: string;
  data: MonthData;
  cards: Card[];
}

const TAB_NAMES: Record<Tab, string> = { tudo: "Tudo", receitas: "Receitas", alelo: "Alelo" };

/** The tab, the search, the filters and the way of seeing are all in the address. */
export function LedgerPage({ month, data, cards }: Props) {
  const openPanel = useOpenPanel();
  const [params, setParams] = useSearchParams();
  const [filtering, setFiltering] = useState(false);
  // The address changes a little after the click. The next change must not start from the old one.
  const latest = useRef(params);
  useLayoutEffect(() => void (latest.current = params), [params]);
  const navigation = useNavigationType();
  const searchInput = useRef<HTMLInputElement>(null);

  const { vale } = data;
  const asked = TABS.find((one) => one === params.get("aba")) ?? "tudo";
  const tab = asked === "alelo" && !vale ? "tudo" : asked;
  const search = params.get("busca") ?? "";
  useLayoutEffect(() => {
    const input = searchInput.current!;
    // For who is typing, the address is always a little late.
    if (navigation === "POP" || document.activeElement !== input) input.value = search;
  }, [search, navigation]);
  const filters = readFilters(params);
  const filtered = countOf(filters) > 0;
  const view = params.get("ver");

  const movements =
    vale && Number(vale.credit) > 0
      ? [...data.movements, creditOf(vale, month)]
      : data.movements;
  const items = itemsOf(movements, tab, filters, search);
  const narrowed = filtered || search.trim() !== "";
  // Who searches or filters wants the list, unless the calendar was asked for after that.
  const mode: Mode =
    view === "calendario" || view === "lista" ? view : narrowed ? "lista" : "calendario";

  function change(edit: (next: URLSearchParams) => URLSearchParams | void, replace = false) {
    const before = latest.current.toString();
    const next = new URLSearchParams(latest.current);
    latest.current = edit(next) ?? next;
    if (latest.current.toString() === before) return;
    setParams(latest.current, { replace, preventScrollReset: true });
  }
  const setTab = (value: Tab) =>
    change((next) => (value === "tudo" ? next.delete("aba") : next.set("aba", value)));
  const setMode = (value: Mode) =>
    change((next) =>
      value === "calendario" && !narrowed ? next.delete("ver") : next.set("ver", value),
    );
  const dropCalendar = (next: URLSearchParams) => {
    if (next.get("ver") === "calendario") next.delete("ver");
  };
  const setSearch = (value: string) =>
    change((next) => {
      dropCalendar(next);
      if (value) next.set("busca", value);
      else next.delete("busca");
    }, true);
  const setFilters = (value: Filters) =>
    change((next) => {
      dropCalendar(next);
      if (countOf(value)) next.delete("aba");
      return writeFilters(next, value);
    });
  const clearFilters = () =>
    change((next) => {
      dropCalendar(next);
      return cleared(next);
    });

  const shared = { items, cards, month, today: data.today, voucher: tab === "alelo" };

  return (
    <div className="page ledger-page">
      <Scene name="ledger/top" className="band">
        <h1 className="visually-hidden">Movimentações de {nameOfMonth(month)}</h1>
        <MonthBar month={month} pathIn={(other) => pathOf(other, "movimentacoes", params)} />
        <Numbers data={data} tab={tab} filters={filters} items={items} />
        <div className="ledger-tools arrive i2">
          <Switch
            className="tabs2"
            label="O que mostrar"
            options={TABS.filter((one) => one !== "alelo" || vale).map((value) => ({
              value,
              label: TAB_NAMES[value],
            }))}
            value={tab}
            onChange={setTab}
          />
          <div className="ledger-search">
            <label>
              <Icon name="busca" />
              <input
                type="search"
                className="search-input"
                placeholder="Buscar lançamento"
                aria-label="Buscar lançamento"
                autoComplete="off"
                ref={searchInput}
                defaultValue={search}
                onChange={(event) => setSearch(event.target.value)}
              />
            </label>
            <button
              type="button"
              className={`outline-button open-filters${filtered ? " active" : ""}`}
              onClick={() => setFiltering(true)}
            >
              {filtered ? `Filtros, ${countOf(filters)}` : "Filtros"}
            </button>
          </div>
          <Switch
            className="switch"
            label="Modo de ver"
            options={[
              { value: "calendario", label: "Calendário", art: <Icon name="cal" /> },
              { value: "lista", label: "Lista", art: <Icon name="lista" /> },
            ]}
            value={mode}
            onChange={setMode}
          />
        </div>
        {filtered && (
          <FilterChips
            filters={filters}
            cards={cards}
            onChange={setFilters}
            onClear={clearFilters}
          />
        )}
      </Scene>

      <Scene name="ledger/body" className="section ledger-body">
        {!items.length ? (
          <Nothing
            month={month}
            tab={tab}
            search={search.trim()}
            filtered={filtered}
            onClearSearch={() => setSearch("")}
            onClearFilters={clearFilters}
          />
        ) : mode === "lista" ? (
          <LedgerList key={`${tab}/${month}`} short={tab === "tudo" && !narrowed} {...shared} />
        ) : (
          <Calendar key={`${tab}/${month}`} {...shared} />
        )}
        {tab === "receitas" && (
          <div className="see-more">
            <button
              type="button"
              className="outline-button"
              onClick={() => openPanel({ panel: "salary", month })}
            >
              Adicionar salário
            </button>
          </div>
        )}
      </Scene>

      {filtering && (
        <FiltersPanel
          filters={filters}
          movements={movements}
          cards={cards}
          onApply={setFilters}
          onClose={() => setFiltering(false)}
        />
      )}
    </div>
  );
}

interface NumbersProps {
  data: MonthData;
  tab: Tab;
  filters: Filters;
  items: Parameters<typeof dayTotals>[0];
}

function Numbers({ data, tab, filters, items }: NumbersProps) {
  const { money, vale } = data;
  const filtered = countOf(filters) > 0;
  const onlyVoucher = filters.methods.length === 1 && filters.methods[0] === VOUCHER;
  // The third one is the color, when it is not the one of expenses.
  let numbers: [string, string, string?][];
  if (tab === "alelo" && vale) {
    const extra = Number(vale.carried) > 0 ? `, mais a sobra de ${formatReais(vale.carried)}` : "";
    numbers = [
      ["Saldo do vale", vale.balance, "var(--tinta)"],
      ["Usamos no mês", vale.spent],
      [`Crédito${extra}`, vale.credit],
    ];
  } else if (tab === "receitas") {
    numbers = [
      ["Entrou", money.received, "var(--apoio)"],
      ["Salários", money.salary],
      ["Dinheiro extra", money.extra],
    ];
    if (Number(money.salary_pending) > 0) numbers.push(["Ainda vai cair", money.salary_pending]);
  } else if (filtered && onlyVoucher) {
    numbers = [["Saiu do vale com estes filtros", dayTotals(items, true).out]];
  } else if (filtered) {
    numbers = [
      ["Saiu com estes filtros", dayTotals(items).out],
      ["No mês todo", money.spent],
    ];
  } else {
    numbers = [
      ["Saiu", money.spent],
      ["Entrou", money.received],
      [money.forecast ? "Vamos ter" : "Dinheiro que temos", money.balance],
    ];
  }
  return (
    <div className="arrive i1">
      <div key={`${tab}/${filtered}`} className="ledger-numbers changed">
        {numbers.map(([name, value, color]) => (
          <div key={name} style={color ? ({ "--p": color } as CSSProperties) : undefined}>
            <span>{name}</span>
            <strong>
              <MoneyText value={value} run={800} />
            </strong>
          </div>
        ))}
      </div>
    </div>
  );
}

interface FilterChipsProps {
  filters: Filters;
  cards: Card[];
  onChange: (filters: Filters) => void;
  onClear: () => void;
}

function FilterChips({ filters, cards, onChange, onClear }: FilterChipsProps) {
  const labels = new Map<string, string>([...KINDS, ...STATES].map((o) => [o.value, o.label]));
  const chosen = (Object.keys(filters) as (keyof Filters)[]).flatMap((group) =>
    filters[group].map((value) => ({
      group,
      value,
      label:
        group === "methods" ? nameOfCard(cards, value) : (labels.get(value) ?? value),
    })),
  );
  return (
    <div className="filter-chips">
      {chosen.map(({ group, value, label }) => (
        <button
          key={`${group}/${value}`}
          type="button"
          className="filter-chip tap"
          aria-label={`Tirar o filtro ${label}`}
          onClick={() => onChange(toggled(filters, group, value))}
        >
          {label}
          <svg viewBox="0 0 12 12" aria-hidden="true">
            <path d="M2 2l8 8M10 2l-8 8" />
          </svg>
        </button>
      ))}
      <button type="button" className="text-button" onClick={onClear}>
        Limpar filtros
      </button>
    </div>
  );
}

interface NothingProps {
  month: string;
  tab: Tab;
  search: string;
  filtered: boolean;
  onClearSearch: () => void;
  onClearFilters: () => void;
}

function Nothing({ month, tab, search, filtered, ...on }: NothingProps) {
  const openPanel = useOpenPanel();
  const name = nameOfMonth(month);
  if (search) {
    return (
      <EmptyState
        title={`Nada com “${search}” em ${name}`}
        text="Confira a escrita ou procure em outro mês."
      >
        <button type="button" className="solid-button" onClick={on.onClearSearch}>
          Limpar busca
        </button>
      </EmptyState>
    );
  }
  if (filtered) {
    return (
      <EmptyState
        title={`Nada com estes filtros em ${name}`}
        text="Tire algum filtro ou procure em outro mês."
      >
        <button type="button" className="solid-button" onClick={on.onClearFilters}>
          Limpar filtros
        </button>
      </EmptyState>
    );
  }
  const titles: Record<Tab, string> = {
    tudo: `Nada lançado em ${name}`,
    receitas: `Nada entrou em ${name}`,
    alelo: `Nada no vale em ${name}`,
  };
  return (
    <EmptyState
      title={titles[tab]}
      text="O salário, as contas fixas e as parcelas entram sozinhos, cada um na sua data."
    >
      <button
        type="button"
        className="solid-button"
        onClick={() => openPanel({ panel: "entry", month })}
      >
        Novo lançamento
      </button>
    </EmptyState>
  );
}
