import { useMemo } from "react";
import type { Section } from "../api/client";
import { lastHeading, useOpenSource } from "../ui/SourceViewer";

export type CellState = "waiting" | "checked" | "indirect" | "direct" | "failed";

const CELLS: Record<CellState, { label: string; style: string }> = {
  direct: { label: "Must change", style: "bg-direct" },
  indirect: { label: "Could be affected", style: "bg-indirect" },
  checked: { label: "Checked, not affected", style: "bg-checked" },
  failed: { label: "Not checked", style: "bg-page border-2 border-danger" },
  waiting: { label: "Waiting", style: "bg-hover" },
};

/** One cell for every section of every document, so what was checked can be seen, not assumed. */
export function CoverageStrip({
  projectId,
  sections,
  states,
}: {
  projectId: number;
  sections: Section[];
  states: Map<number, CellState>;
}) {
  const openSource = useOpenSource();
  const byDocument = useMemo(() => Map.groupBy(sections, (section) => section.document), [sections]);
  const stateOf = (section: Section) => states.get(section.id) ?? "waiting";
  const counts = Map.groupBy(sections, stateOf);

  return (
    <section aria-label="Section coverage">
      <div className="flex max-h-32 flex-wrap gap-x-4 gap-y-2 overflow-y-auto py-0.5">
        {[...byDocument].map(([document, documentSections]) => (
          <div key={document} className="min-w-0">
            <p className="mb-1 max-w-60 truncate text-xs text-quiet">{document}</p>
            <div className="flex flex-wrap gap-0.5">
              {documentSections.map((section) => {
                const cell = CELLS[stateOf(section)];
                return (
                  <button
                    key={section.id}
                    type="button"
                    tabIndex={-1}
                    aria-hidden
                    title={`${lastHeading(section.heading)}: ${cell.label.toLowerCase()}`}
                    onClick={() => openSource({ projectId, sectionId: section.id })}
                    className={`h-5 w-2.5 rounded-[3px] transition-[background-color,scale] duration-300 ease-out hover:scale-y-125 ${cell.style}`}
                  />
                );
              })}
            </div>
          </div>
        ))}
      </div>
      <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[0.8125rem] text-quiet">
        {(Object.keys(CELLS) as CellState[]).map((state) => {
          const count = counts.get(state)?.length ?? 0;
          if (count === 0) return null;
          return (
            <li key={state} className="flex items-center gap-1.5">
              <span className={`size-2.5 rounded-[3px] ${CELLS[state].style}`} aria-hidden />
              <span className="font-semibold text-ink tabular-nums">{count}</span>
              {CELLS[state].label}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
