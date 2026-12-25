import { Check, X } from "lucide-react";
import * as m from "motion/react-m";
import type { ReactNode } from "react";
import { DOCUMENTS, PARTS, QUESTION, REQUEST } from "./example";
import { TRAVEL } from "./motion";

const STEPS = [
  {
    title: "Add your documents",
    text: "Specs, rules, API notes, design guides. Markdown, text and PDF files work.",
    fill: "bg-doc-product",
    Picture: Documents,
  },
  {
    title: "Connect your code folder",
    text: "Optional. The plan can then name real files and spot what isn’t built yet.",
    fill: "bg-doc-billing",
    Picture: CodeFolder,
  },
  {
    title: "Describe one change",
    text: "A sentence is enough. Answer the questions, then copy the prompt.",
    fill: "bg-doc-api",
    Picture: Change,
  },
];

/** The three steps, each next to what it looks like with the example project. */
export function Start() {
  return (
    <>
      <ol className="grid gap-4">
        {STEPS.map(({ title, text, fill, Picture }, index) => (
          <li
            key={title}
            className={`lp-paper lp-shade grid items-center gap-8 overflow-clip rounded-2xl p-6 text-on-doc md:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)] md:gap-12 lg:px-10 lg:py-9 ${fill}`}
          >
            <div className="flex gap-5 lg:gap-7">
              <span className="text-5xl leading-none font-medium tracking-[-0.04em] tabular-nums lg:text-6xl">
                {index + 1}
              </span>
              <div>
                <h3 className="text-2xl leading-tight font-medium tracking-[-0.015em] lg:text-[1.75rem]">{title}</h3>
                <p className="mt-2 max-w-[24rem]">{text}</p>
              </div>
            </div>
            <Picture />
          </li>
        ))}
      </ol>
      <p className="mt-6 text-quiet">
        To run it you need Node 22, uv, and either Ollama for the local model or an OpenRouter key.
      </p>
    </>
  );
}

/** Puts its children in place one after another, once they are on screen. */
function Arrive({ index, className, children }: { index: number; className: string; children: ReactNode }) {
  return (
    <m.li
      initial={{ opacity: 0, y: 40 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount: 0.3 }}
      transition={{ ...TRAVEL, delay: index * 0.1 }}
      className={className}
    >
      {children}
    </m.li>
  );
}

function Documents() {
  return (
    <ul className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {DOCUMENTS.map(({ name, sections }, index) => (
        <Arrive key={name} index={index} className="lp-paper rounded-lg bg-on-field p-4">
          <p className="font-medium">{name}</p>
          <p className="text-sm">{sections.length} sections</p>
          <ul className="mt-3 border-t border-on-doc/20 pt-2.5 text-sm leading-6">
            {sections.slice(0, 3).map(([section]) => (
              <li key={section} className="truncate">
                {section}
              </li>
            ))}
          </ul>
        </Arrive>
      ))}
    </ul>
  );
}

function CodeFolder() {
  return (
    <ul>
      {PARTS.map(({ name, file }, index) => (
        <Arrive
          key={name}
          index={index}
          className="flex min-h-12 items-center gap-3 border-on-doc/20 not-first:border-t"
        >
          {file ? <Check className="size-4.5 shrink-0" aria-hidden /> : <X className="size-4.5 shrink-0" aria-hidden />}
          <span className="font-medium">{name}</span>
          <span className={`ml-auto truncate ${file ? "font-mono text-sm" : "font-medium"}`}>{file ?? "Not built yet"}</span>
        </Arrive>
      ))}
    </ul>
  );
}

function Change() {
  return (
    <div>
      <p className="text-[clamp(1.375rem,2.2vw,2rem)] leading-[1.15] font-medium tracking-[-0.02em] text-balance">
        “{REQUEST}”
      </p>
      <p className="mt-6 border-t border-on-doc/20 pt-4">{QUESTION.text}</p>
      <ul className="mt-3 flex flex-wrap gap-2">
        {QUESTION.options.map(({ label }, index) => (
          <Arrive
            key={label}
            index={index}
            className={`flex min-h-10 items-center gap-2 rounded-full border border-on-doc px-4 font-medium ${index === QUESTION.suggested ? "bg-on-doc text-on-field" : ""}`}
          >
            {index === QUESTION.suggested && <Check className="size-4" aria-hidden />}
            {label}
          </Arrive>
        ))}
      </ul>
    </div>
  );
}
