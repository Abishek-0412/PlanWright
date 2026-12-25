import { LayoutGroup } from "motion/react";
import * as m from "motion/react-m";
import { useState } from "react";
import { TRAVEL } from "./motion";
import { Segmented } from "./Segmented";

const MODES = ["Local model", "Hosted model"] as const;
type Mode = (typeof MODES)[number];

const ITEMS = [
  { name: "Document text", leaves: true },
  { name: "File paths", leaves: true },
  { name: "Function and table names", leaves: true },
  { name: "Your code itself", leaves: false },
];

const FACTS: Record<Mode, Array<[string, string]>> = {
  "Local model": [
    ["Cost", "Free"],
    ["Plans", "Good at finding what’s affected, thin plans"],
    ["Best for", "Private work and quick checks"],
  ],
  "Hosted model": [
    ["Cost", "Free models with a daily limit, or paid ones"],
    ["Plans", "Fuller plans and better questions"],
    ["Best for", "Plans you’ll hand to an agent"],
  ],
};

/** What leaves the computer with each kind of model. Switching moves the data across the line. */
export function Privacy() {
  const [mode, setMode] = useState<Mode>("Local model");
  const isHosted = mode === "Hosted model";
  const side = (sent: boolean) => ITEMS.filter((item) => (isHosted && item.leaves) === sent);
  return (
    <div className="overflow-clip rounded-3xl border border-line">
      <div className="px-6 py-5 lg:px-10">
        <Segmented label="Kind of model" options={MODES} value={mode} onChange={setMode} />
      </div>
      <LayoutGroup>
        <div className="grid border-t border-line md:grid-cols-2" aria-live="polite">
          <Side title="Stays on your computer" items={side(false)} empty="" />
          <Side title="Sent to OpenRouter" items={side(true)} empty="Nothing" isFar />
        </div>
      </LayoutGroup>
      <dl className="grid border-t border-line md:grid-cols-3">
        {FACTS[mode].map(([term, text], index) => (
          <div
            key={term}
            className={`px-6 py-5 lg:px-10 ${index > 0 ? "border-t border-line md:border-t-0 md:border-l" : ""}`}
          >
            <dt className="text-sm text-quiet">{term}</dt>
            <m.dd key={text} initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="mt-1 font-medium">
              {text}
            </m.dd>
          </div>
        ))}
      </dl>
      <p className="border-t border-line px-6 py-5 text-[0.9375rem] text-quiet lg:px-10">
        Free hosted models may keep what you send, so use the local one for private documents. You switch in one settings
        file.
      </p>
    </div>
  );
}

function Side({
  title,
  items,
  empty,
  isFar = false,
}: {
  title: string;
  items: typeof ITEMS;
  empty: string;
  isFar?: boolean;
}) {
  return (
    <div className={`min-h-72 p-6 lg:p-10 ${isFar ? "border-t border-dashed border-control md:border-t-0 md:border-l" : ""}`}>
      <h3 className="font-medium">{title}</h3>
      <ul className="mt-5 flex flex-col items-start gap-2">
        {items.map(({ name }) => (
          <m.li
            key={name}
            layoutId={`data-${name}`}
            transition={TRAVEL}
            className={`relative z-1 rounded-md border px-3.5 py-2 ${isFar ? "border-highlight bg-highlight/12" : "border-line bg-page"}`}
          >
            {name}
          </m.li>
        ))}
        {items.length === 0 && <li className="text-quiet">{empty}</li>}
      </ul>
    </div>
  );
}
