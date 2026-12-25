import * as m from "motion/react-m";
import { useState } from "react";
import { PARTS } from "./example";
import { EASE } from "./motion";

/** The files in the order they sit in the folder, so the threads have to cross to reach their names. */
const FILES = PARTS.flatMap(({ file }) => file ?? []).sort((a, b) => b.localeCompare(a));
const ROW = 88;
const centre = (row: number) => row * ROW + ROW / 2;

/** Names from the documents, tied to the files that prove they exist. One thread finds nothing to hold on to. */
export function CodeLinks() {
  const [lit, setLit] = useState(-1);
  return (
    <div className="lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)_minmax(0,1fr)]">
      <ul>
        {PARTS.map(({ name, looked, file }, index) => (
          <li
            key={name}
            style={{ height: ROW }}
            className="flex flex-col justify-center"
            onPointerEnter={() => setLit(index)}
            onPointerLeave={() => setLit(-1)}
          >
            <p className="text-xl font-medium lg:text-2xl">{name}</p>
            <p className="font-mono text-xs text-quiet">
              {looked}
              <span className="lg:hidden">, {file ?? "not built yet"}</span>
            </p>
          </li>
        ))}
      </ul>
      <svg
        viewBox={`0 0 400 ${PARTS.length * ROW}`}
        preserveAspectRatio="none"
        fill="none"
        aria-hidden
        style={{ height: PARTS.length * ROW }}
        className="w-full overflow-visible max-lg:hidden"
      >
        {PARTS.map(({ name, file }, index) => {
          const from = centre(index);
          const to = file ? centre(FILES.indexOf(file)) : from;
          return (
            <m.path
              key={name}
              d={file ? `M0 ${from}C190 ${from} 210 ${to} 390 ${to}` : `M0 ${from}C80 ${from} 120 ${from + 26} 190 ${from + 8}`}
              vectorEffect="non-scaling-stroke"
              initial={{ pathLength: 0 }}
              whileInView={{ pathLength: 1 }}
              viewport={{ once: true, amount: 0.6 }}
              transition={{ duration: file ? 1.1 : 0.7, ease: EASE, delay: 0.15 + index * 0.18 }}
              className={`transition-opacity duration-300 ${file ? "stroke-accent" : "stroke-direct"} ${lit === index ? "stroke-[3.5]" : "stroke-[1.75]"} ${lit >= 0 && lit !== index ? "opacity-25" : ""}`}
            />
          );
        })}
      </svg>
      <ul className="max-lg:hidden">
        {FILES.map((file) => (
          <li key={file} style={{ height: ROW }} className="flex items-center">
            <code
              className={`rounded-lg px-4 py-2.5 font-mono text-sm transition-colors duration-300 ${PARTS[lit]?.file === file ? "bg-accent text-on-accent" : "bg-tint"}`}
            >
              {file}
            </code>
          </li>
        ))}
        <li style={{ height: ROW }} className="flex items-center font-medium text-direct-ink">
          Nothing found: not built yet
        </li>
      </ul>
    </div>
  );
}
