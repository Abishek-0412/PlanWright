import { X } from "lucide-react";
import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { api, type Source } from "../api/client";
import { errorText } from "../app/useResource";
import { IconButton, LoadingLines, Notice } from "./controls";

/** A saved copy of a section, or the id of a current one to load. */
type Target = Source | { projectId: number; sectionId: number };
const OpenSource = createContext<(target: Target) => void>(() => {});
export const useOpenSource = () => useContext(OpenSource);

export function SourceViewerProvider({ children }: { children: ReactNode }) {
  const [target, setTarget] = useState<Target | null>(null);
  return (
    <OpenSource value={setTarget}>
      {children}
      {target && <SourceViewer target={target} onClose={() => setTarget(null)} />}
    </OpenSource>
  );
}

function SourceViewer({ target, onClose }: { target: Target; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [source, setSource] = useState<Source | null>("text" in target ? target : null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => dialog.current?.showModal(), []);
  useEffect(() => {
    if ("text" in target) return;
    api.section(target.projectId, target.sectionId).then(setSource, (reason) => setError(errorText(reason)));
  }, [target]);

  return (
    <dialog
      ref={dialog}
      aria-label="Source section"
      onClose={onClose}
      {...{ closedby: "any" }}
      className="my-0 mr-0 ml-auto h-dvh max-h-none w-[min(38rem,100vw)] max-w-none bg-raised text-ink shadow-[-12px_0_40px_rgb(0_0_0/0.16)] transition-transform duration-200 ease-out starting:translate-x-8"
    >
      <div className="flex h-full flex-col">
        <header className="flex items-start gap-3 border-b border-line px-6 py-4">
          <div className="min-w-0 flex-1">
            <h1 className="font-semibold">{source?.heading ?? "Source"}</h1>
            {source && (
              <p className="mt-0.5 text-sm break-all text-quiet">
                {source.document}, lines {source.line_start} to {source.line_end}
              </p>
            )}
          </div>
          <IconButton label="Close" onClick={() => dialog.current?.close()}>
            <X className="size-4.5" aria-hidden />
          </IconButton>
        </header>
        <div className="flex-1 overflow-auto px-6 py-5" tabIndex={0}>
          {error && <Notice>{error}</Notice>}
          {!source && !error && <LoadingLines label="Loading section" />}
          {source && (
            <pre className="font-mono text-[0.8125rem] leading-relaxed break-words whitespace-pre-wrap">{source.text}</pre>
          )}
        </div>
      </div>
    </dialog>
  );
}

export function SourceLinks({ sources }: { sources: Source[] }) {
  const openSource = useOpenSource();
  if (sources.length === 0) return <p className="text-sm text-quiet">No source section given. Check this one yourself.</p>;
  return (
    <ul aria-label="Sources" className="flex flex-wrap gap-1.5">
      {sources.map((source) => (
        <li key={source.id} className="max-w-full">
          <button
            type="button"
            onClick={() => openSource(source)}
            title={`${source.document}, lines ${source.line_start} to ${source.line_end}`}
            className="max-w-full truncate rounded-md bg-tint px-2 py-1 text-[0.8125rem] font-medium text-accent transition-colors hover:bg-hover"
          >
            {lastHeading(source.heading)}
            <span className="font-normal text-quiet"> in {source.document}</span>
          </button>
        </li>
      ))}
    </ul>
  );
}

export const lastHeading = (heading: string) => heading.split(" > ").at(-1) ?? heading;
