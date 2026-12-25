import { FileText, Trash2, Upload } from "lucide-react";
import { useRef, useState, type DragEvent } from "react";
import { api, streamJob, type Document, type ItemKind, type Project, type Section, type SystemStatus } from "../api/client";
import { errorText, useResource } from "../app/useResource";
import { Button, ConfirmDialog, IconButton, LoadingLines, Notice } from "../ui/controls";
import { CodeFolderPanel } from "./CodeFolderPanel";
import { lastHeading, useOpenSource } from "../ui/SourceViewer";

const KIND_TITLES: Record<ItemKind, string> = {
  feature: "Features",
  screen: "Screens",
  api: "APIs",
  data: "Data",
  rule: "Rules",
  integration: "Integrations",
  operation: "Operations",
};

export function DocumentsView({
  project,
  system,
  onChanged,
}: {
  project: Project;
  system: SystemStatus;
  onChanged: () => void;
}) {
  const documents = useResource(`documents-${project.id}`, () => api.documents(project.id));
  const sections = useResource(`sections-${project.id}`, () => api.sections(project.id));
  const [deleting, setDeleting] = useState<Document | null>(null);

  const refresh = () => {
    void documents.reload();
    void sections.reload();
    onChanged();
  };

  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto max-w-4xl px-6 py-8">
        <h1 className="text-2xl font-semibold">Documents</h1>
        <p className="mt-1.5 max-w-prose text-quiet">
          Specs, API notes, design guides and decisions. Upload a file with the same name to replace it.
        </p>
        <UploadArea projectId={project.id} system={system} onUploaded={refresh} />
        {documents.error && <Notice>{documents.error}</Notice>}
        {!documents.data && !documents.error && <LoadingLines label="Loading documents" />}
        {documents.data && documents.data.length > 0 && (
          <ul className="mt-6 divide-y divide-line border-y border-line">
            {documents.data.map((document) => (
              <li key={document.id} className="flex items-center gap-3 py-2.5">
                <FileText className="size-4.5 shrink-0 text-quiet" aria-hidden />
                <span className="min-w-0 flex-1 truncate font-medium">{document.name}</span>
                <span className="text-sm text-quiet tabular-nums">
                  {document.section_count} {document.section_count === 1 ? "section" : "sections"}
                </span>
                <IconButton label={`Delete ${document.name}`} onClick={() => setDeleting(document)}>
                  <Trash2 className="size-4" aria-hidden />
                </IconButton>
              </li>
            ))}
          </ul>
        )}
        <CodeFolderPanel projectId={project.id} system={system} />
        {sections.data && sections.data.length > 0 && (
          <ProjectMap projectId={project.id} sections={sections.data} system={system} reload={sections.reload} />
        )}
      </div>
      {deleting && (
        <ConfirmDialog
          title={`Delete ${deleting.name}?`}
          action="Delete document"
          onClose={() => setDeleting(null)}
          onConfirm={() => void api.deleteDocument(deleting.id).finally(refresh)}
        >
          New changes will no longer be checked against it. Finished plans keep the sections they cite.
        </ConfirmDialog>
      )}
    </div>
  );
}

function UploadArea({
  projectId,
  system,
  onUploaded,
}: {
  projectId: number;
  system: SystemStatus;
  onUploaded: () => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [isOver, setIsOver] = useState(false);
  const [uploading, setUploading] = useState<string | null>(null);
  const [errors, setErrors] = useState<string[]>([]);

  const upload = async (files: File[]) => {
    const failures: string[] = [];
    for (const file of files) {
      setUploading(file.name);
      try {
        await api.uploadDocument(projectId, file);
      } catch (error) {
        failures.push(errorText(error));
      }
    }
    setUploading(null);
    setErrors(failures);
    onUploaded();
  };
  const drop = (event: DragEvent) => {
    event.preventDefault();
    setIsOver(false);
    if (!uploading) void upload([...event.dataTransfer.files]);
  };

  return (
    <div className="mt-6 space-y-3">
      <div
        onDragOver={(event) => {
          event.preventDefault();
          setIsOver(true);
        }}
        onDragLeave={() => setIsOver(false)}
        onDrop={drop}
        className={`flex flex-wrap items-center gap-x-4 gap-y-3 rounded-xl border border-dashed px-5 py-5 transition-colors ${isOver ? "border-accent bg-tint" : "border-control/70"}`}
      >
        <Button variant="primary" disabled={uploading !== null} onClick={() => input.current?.click()}>
          <Upload className="size-4" aria-hidden />
          Add files
        </Button>
        <p role="status" className="text-sm text-quiet">
          {uploading
            ? `Adding ${uploading}`
            : `Or drop them here. Markdown, text or PDF, up to ${system.max_upload_mb} MB each.`}
        </p>
        <input
          ref={input}
          type="file"
          multiple
          hidden
          accept={system.supported_files.join(",")}
          onChange={(event) => {
            void upload([...(event.target.files ?? [])]);
            event.target.value = "";
          }}
        />
      </div>
      {errors.map((error) => (
        <Notice key={error}>{error}</Notice>
      ))}
    </div>
  );
}

function ProjectMap({
  projectId,
  sections,
  system,
  reload,
}: {
  projectId: number;
  sections: Section[];
  system: SystemStatus;
  reload: () => Promise<void>;
}) {
  const openSource = useOpenSource();
  const [done, setDone] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const unread = sections.filter((section) => section.summary === null);
  const entries = sections.flatMap((section) => section.items.map((item) => ({ ...item, section })));
  const byKind = Map.groupBy(entries, (entry) => entry.kind);

  const build = async () => {
    setError(null);
    setDone(sections.length - unread.length);
    try {
      for await (const event of streamJob(`/projects/${projectId}/map`, {})) {
        if (event.type === "progress") setDone(event.done);
      }
    } catch (reason) {
      setError(errorText(reason));
    }
    await reload();
    setDone(null);
  };

  return (
    <section className="mt-12">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">Project map</h2>
          <p className="mt-1 max-w-prose text-quiet">
            What each section defines. It helps the planner see how the project fits together.
          </p>
        </div>
        {unread.length > 0 && (
          <Button onClick={() => void build()} disabled={done !== null || system.problem !== null}>
            {done !== null ? "Reading" : entries.length > 0 ? `Read ${unread.length} more` : "Build the map"}
          </Button>
        )}
      </div>
      {done !== null && (
        <div className="mt-4">
          <progress className="h-1.5 w-full" value={done} max={sections.length} aria-label="Sections read" />
          <p role="status" className="text-sm text-quiet tabular-nums">
            {done} of {sections.length} sections read
          </p>
        </div>
      )}
      {error && (
        <div className="mt-4">
          <Notice>{error}</Notice>
        </div>
      )}
      <dl className="mt-5 divide-y divide-line border-t border-line">
        {system.map_kinds.map((kind) => {
          const items = byKind.get(kind);
          if (!items) return null;
          return (
            <div key={kind} className="grid gap-x-6 gap-y-2 py-4 sm:grid-cols-[8rem_1fr]">
              <dt className="font-semibold">{KIND_TITLES[kind]}</dt>
              <dd className="flex flex-wrap gap-1.5">
                {items.map(({ name, section }) => (
                  <button
                    key={`${section.id}-${name}`}
                    type="button"
                    title={`${lastHeading(section.heading)}: ${section.summary}`}
                    onClick={() => openSource({ projectId, sectionId: section.id })}
                    className="rounded-md bg-hover px-2.5 py-1 text-left text-sm transition-colors hover:bg-tint hover:text-accent"
                  >
                    {name}
                  </button>
                ))}
              </dd>
            </div>
          );
        })}
      </dl>
    </section>
  );
}
