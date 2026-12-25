import { Check, Copy, Download } from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";
import type { Change, CodeCheck, Plan, Section, Source } from "../api/client";
import { Button, EmptyState } from "../ui/controls";
import { lastHeading, SourceLinks, useOpenSource } from "../ui/SourceViewer";

type State = Change["state"];

const pickSources = (sources: Source[], ids: number[]) =>
  ids.flatMap((id) => sources.find((source) => source.id === id) ?? []);

function Block({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mt-9 first:mt-0">
      <h2 className="mb-3 text-lg font-semibold">{title}</h2>
      {children}
    </section>
  );
}

/** Plans mark names from the code with backticks. */
function CodeText({ children }: { children: string }) {
  return children.split(/`([^`]+)`/).map((part, index) =>
    index % 2 === 1 ? (
      <code key={index} className="rounded bg-hover px-1 py-px font-mono text-[0.85em]">
        {part}
      </code>
    ) : (
      part
    ),
  );
}

function Lines({ items }: { items: string[] }) {
  return (
    <ul className="list-disc space-y-1 pl-5 marker:text-control">
      {items.map((item) => (
        <li key={item}>
          <CodeText>{item}</CodeText>
        </li>
      ))}
    </ul>
  );
}

export function ImpactPanel({ state, sections, projectId }: { state: State; sections: Section[]; projectId: number }) {
  const openSource = useOpenSource();
  const { analysis, code, coverage, sources = [] } = state;
  if (!coverage) {
    return (
      <EmptyState title="Nothing checked yet">
        Describe the change in the conversation. Every section of every document is then checked against it.
      </EmptyState>
    );
  }
  const unread = new Set([...coverage.unchecked_ids, ...(coverage.unread_ids ?? [])]);
  const needsReview = sections.filter((section) => unread.has(section.id));
  return (
    <>
      {analysis && analysis.conflicts.length > 0 && (
        <Block title="Conflicts to settle">
          <ul className="space-y-3">
            {analysis.conflicts.map((conflict) => (
              <li key={conflict.description} className="rounded-lg bg-indirect/20 px-4 py-3">
                <p className="mb-2.5"><CodeText>{conflict.description}</CodeText></p>
                <SourceLinks sources={pickSources(sources, conflict.section_ids)} />
              </li>
            ))}
          </ul>
        </Block>
      )}
      {code && <CodeBlock code={code} />}
      {analysis && (
        <Block title="What changes">
          <ul className="divide-y divide-line">
            {analysis.impacts.map((impact) => (
              <li key={`${impact.kind}-${impact.area}`} className="py-4 first:pt-0">
                <h3 className="font-semibold">
                  {impact.area} <span className="font-normal text-quiet">{impact.kind}</span>
                </h3>
                <p className="mt-1 mb-2.5 max-w-prose"><CodeText>{impact.effect}</CodeText></p>
                <SourceLinks sources={pickSources(sources, impact.section_ids)} />
              </li>
            ))}
          </ul>
        </Block>
      )}
      {needsReview.length > 0 && (
        <Block title="Review these yourself">
          <p className="mb-3 max-w-prose text-quiet">
            These sections were not read in full, so the plan may miss something in them.
          </p>
          <ul className="space-y-1">
            {needsReview.map((section) => (
              <li key={section.id}>
                <button
                  type="button"
                  className="text-left text-accent underline underline-offset-3"
                  onClick={() => openSource({ projectId, sectionId: section.id })}
                >
                  {lastHeading(section.heading)}
                </button>
                <span className="text-quiet"> in {section.document}</span>
              </li>
            ))}
          </ul>
        </Block>
      )}
      <Block title="Affected sections">
        <ul className="divide-y divide-line">
          {coverage.affected.map((impact) => {
            const source = sources.find((candidate) => candidate.id === impact.section_id);
            const isDirect = impact.level === "direct";
            return (
              <li key={impact.section_id} className="grid gap-x-5 gap-y-1.5 py-3 first:pt-0 sm:grid-cols-[8.5rem_1fr]">
                <span className={`text-sm font-semibold ${isDirect ? "text-direct-ink" : "text-indirect-ink"}`}>
                  {isDirect ? "Must change" : "Could be affected"}
                </span>
                <div className="min-w-0">
                  <p className="mb-2">{impact.reason}</p>
                  {source && <SourceLinks sources={[source]} />}
                </div>
              </li>
            );
          })}
        </ul>
      </Block>
    </>
  );
}

/** What the documents describe, compared with the connected code folder. */
function CodeBlock({ code }: { code: CodeCheck }) {
  const missing = code.parts.filter((part) => part.files.length === 0);
  const found = code.parts.filter((part) => part.files.length > 0);
  return (
    <Block title="Compared with your code">
      <p className="mb-4 max-w-prose text-quiet">
        {code.file_count.toLocaleString()} files were searched for the names these documents use.
      </p>
      {code.parts.length === 0 && <p>The documents name nothing specific enough to look for.</p>}
      <ul className="divide-y divide-line">
        {[...missing, ...found].map((part) => (
          <li
            key={`${part.section_id}-${part.name}`}
            className="grid gap-x-5 gap-y-1.5 py-3 first:pt-0 sm:grid-cols-[8.5rem_1fr]"
          >
            <span className={`text-sm font-semibold ${part.files.length > 0 ? "text-accent" : "text-direct-ink"}`}>
              {part.files.length > 0 ? "Found" : "Not found"}
            </span>
            <div className="min-w-0">
              <p className="font-medium">{part.name}</p>
              <p className="mt-0.5 text-sm break-words text-quiet">
                {part.files.length > 0 ? part.files.join(", ") : `No match for ${part.search_terms.join(", ")}`}
              </p>
            </div>
          </li>
        ))}
      </ul>
    </Block>
  );
}

export function PlanPanel({ plan, code, sources }: { plan: Plan; code: CodeCheck | null; sources: Source[] }) {
  return (
    <>
      <p className="mb-8 max-w-prose text-lg leading-normal text-pretty">{plan.summary}</p>
      <Block title="Tasks">
        <ol className="space-y-7">
          {plan.tasks.map((task) => (
            <li key={task.id} className="grid grid-cols-[2.25rem_1fr]">
              <span className="font-semibold text-accent tabular-nums">{task.id}</span>
              <div className="min-w-0">
                <h3 className="font-semibold"><CodeText>{task.title}</CodeText></h3>
                {task.depends_on.length > 0 && (
                  <p className="text-sm text-quiet">After {task.depends_on.join(", ")}</p>
                )}
                {task.files.length > 0 && (
                  <ul aria-label="Files" className="mt-1.5 flex flex-wrap gap-1.5">
                    {task.files.map((file) => (
                      <li key={file.path} className="max-w-full rounded-md bg-hover px-2 py-0.5 font-mono text-[0.8125rem] break-all">
                        {file.path}
                        {file.is_new && <span className="font-sans font-semibold text-accent"> new</span>}
                      </li>
                    ))}
                  </ul>
                )}
                <div className="mt-2 max-w-prose">
                  <Lines items={task.details} />
                </div>
                <h4 className="mt-3.5 mb-1 text-sm font-semibold">Done when</h4>
                <ul className="mb-3 max-w-prose space-y-1">
                  {task.done_when.map((check) => (
                    <li key={check} className="flex gap-2">
                      <Check className="mt-1 size-3.5 shrink-0 text-accent" aria-hidden />
                      <span>
                        <CodeText>{check}</CodeText>
                      </span>
                    </li>
                  ))}
                </ul>
                <SourceLinks sources={pickSources(sources, task.section_ids)} />
              </div>
            </li>
          ))}
        </ol>
      </Block>
      {(
        [
          ["File paths to confirm", code?.unsettled_paths ?? []],
          ["In scope", plan.in_scope],
          ["Out of scope", plan.out_of_scope],
          ["Must not change", plan.must_not_change],
          ["Assumptions", plan.assumptions],
          ["Risks", plan.risks],
        ] as const
      ).map(
        ([title, items]) =>
          items.length > 0 && (
            <Block key={title} title={title}>
              <div className="max-w-prose">
                <Lines items={items} />
              </div>
            </Block>
          ),
      )}
    </>
  );
}

const PREVIEW_POLICY =
  '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; img-src data:">';

/** The HTML was written by a model: an empty sandbox blocks scripts, forms and navigation of this page. */
const toPreviewDocument = (html: string) =>
  `<!doctype html>${PREVIEW_POLICY}${html.replace(/^\s*<!doctype[^>]*>/i, "")}`;

export function DesignPanel({ plan, html }: { plan: Plan; html: string | null }) {
  const [isNarrow, setIsNarrow] = useState(false);
  const preview = useMemo(() => (html ? toPreviewDocument(html) : null), [html]);
  if (plan.screens.length === 0) {
    return <EmptyState title="No interface work">This change does not add or alter a screen.</EmptyState>;
  }
  return (
    <>
      {preview && (
        <Block title="Preview">
          <div role="group" aria-label="Preview width" className="mb-3 flex gap-1.5">
            {[false, true].map((narrow) => (
              <button
                key={String(narrow)}
                type="button"
                aria-pressed={isNarrow === narrow}
                onClick={() => setIsNarrow(narrow)}
                className="min-h-8 rounded-md px-3 text-sm font-medium text-quiet hover:bg-hover aria-pressed:bg-tint aria-pressed:text-accent"
              >
                {narrow ? "Phone" : "Full width"}
              </button>
            ))}
          </div>
          <div className="rounded-xl bg-rail p-3">
            <iframe
              title="Interface preview"
              sandbox=""
              srcDoc={preview}
              className="mx-auto block h-[36rem] rounded-lg border border-line bg-white transition-[width] duration-200 ease-out"
              style={{ width: isNarrow ? 390 : "100%", maxWidth: "100%", colorScheme: "light" }}
            />
          </div>
        </Block>
      )}
      {plan.screens.map((screen) => (
        <Block key={screen.name} title={screen.name}>
          <div className="max-w-prose space-y-3">
            <p>{screen.purpose}</p>
            <p>{screen.layout}</p>
            <h3 className="font-semibold">States</h3>
            <Lines items={screen.states} />
            <h3 className="font-semibold">Behaviour</h3>
            <Lines items={screen.behaviour} />
          </div>
        </Block>
      ))}
    </>
  );
}

export function PromptPanel({ prompt, title }: { prompt: string; title: string }) {
  const [copyState, setCopyState] = useState<"idle" | "copied" | "failed">("idle");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(prompt);
      setCopyState("copied");
    } catch {
      setCopyState("failed");
    }
    setTimeout(() => setCopyState("idle"), 2500);
  };
  const download = () => {
    const url = URL.createObjectURL(new Blob([prompt], { type: "text/markdown" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `${title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "plan"}.md`;
    link.click();
    URL.revokeObjectURL(url);
  };
  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Button variant="primary" onClick={copy}>
          {copyState === "copied" ? <Check className="size-4" aria-hidden /> : <Copy className="size-4" aria-hidden />}
          {copyState === "copied" ? "Copied" : "Copy prompt"}
        </Button>
        <Button onClick={download}>
          <Download className="size-4" aria-hidden />
          Download
        </Button>
        <p role="status" className="text-sm text-quiet">
          {copyState === "failed"
            ? "The browser blocked copying. Use Download instead."
            : "Paste it into your coding agent, inside the project's repository."}
        </p>
      </div>
      <pre
        tabIndex={0}
        aria-label="Prompt"
        className="rounded-xl bg-rail px-5 py-4 font-mono text-[0.8125rem] leading-relaxed break-words whitespace-pre-wrap"
      >
        {prompt}
      </pre>
    </>
  );
}
