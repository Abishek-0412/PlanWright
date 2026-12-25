import { CONFLICT, DOCUMENTS, IMPACTS, SHARED_IMPACT, type Level } from "./example";

/** The --color-doc-* token of each document, the same wherever the document appears. */
const FILL: Record<string, string> = {
  "product.md": "bg-doc-product",
  "billing.md": "bg-doc-billing",
  "api.md": "bg-doc-api",
  "interface.md": "bg-doc-interface",
};
export const documentFill = (name: string) => FILL[name];

export type Page = {
  title: string;
  document: string;
  row: number;
  column: number;
  level: Level;
  topics: string;
  /** What the change means for it, if it has to change. */
  effect?: string;
  /** Its place in TASKS and in CONFLICT, or -1. */
  task: number;
  side: number;
};

/** Every section of the example's documents, in order. They are the cast of the whole page. */
export const PAGES: Page[] = DOCUMENTS.flatMap(({ name, sections }, row) =>
  sections.map(([title, level, topics], column) => ({
    title,
    document: name,
    row,
    column,
    level,
    topics,
    effect: [...IMPACTS, SHARED_IMPACT].find((impact) => impact.area === title && impact.source === name)?.effect,
    task: IMPACTS.findIndex((impact) => impact.area === title && impact.source === name),
    side: CONFLICT.findIndex((side) => side.section === title && side.source === name),
  })),
);

export const affects = (a: Page, b: Page) => a !== b && [...a.topics].some((topic) => b.topics.includes(topic));
