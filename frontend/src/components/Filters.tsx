import type { CityConfig } from "../types";

export type ShowFilter = "open" | "fixed" | "all";

interface Props {
  types: CityConfig["report_types"];
  type: string | null;
  onType: (type: string | null) => void;
  show: ShowFilter;
  onShow: (show: ShowFilter) => void;
}

const SHOW_OPTIONS: { value: ShowFilter; label: string }[] = [
  { value: "open", label: "Open" },
  { value: "fixed", label: "Recently fixed" },
  { value: "all", label: "Both" },
];

export function Filters({ types, type, onType, show, onShow }: Props) {
  const choices = [{ key: null, label: "All types" }, ...types.filter((t) => t.key !== "not_relevant")];
  return (
    <div className="filters">
      <div className="chips" role="group" aria-label="Filter by type">
        {choices.map((choice) => (
          <button
            key={choice.key ?? "all"}
            type="button"
            className="chip"
            aria-pressed={type === choice.key}
            onClick={() => onType(choice.key)}
          >
            {choice.label}
          </button>
        ))}
      </div>
      <div className="segmented" role="group" aria-label="Show">
        {SHOW_OPTIONS.map((option) => (
          <button
            key={option.value}
            type="button"
            aria-pressed={show === option.value}
            onClick={() => onShow(option.value)}
          >
            {option.label}
          </button>
        ))}
      </div>
    </div>
  );
}
