import { FileText, MessagesSquare, Plus, Trash2 } from "lucide-react";
import { useState, type ReactNode } from "react";
import { api, type ChangeSummary, type Project, type SystemStatus } from "../api/client";
import { Button, ConfirmDialog, IconButton, Notice } from "../ui/controls";
import { SignOutButton } from "./SignOutButton";
import { goTo, hrefTo, PROJECTS_HREF, type View } from "./route";
import { errorText, type Resource } from "./useResource";

const STATUS_TEXT: Record<ChangeSummary["status"], string> = {
  draft: "Not finished",
  needs_answers: "Waiting for your answers",
  planned: "Plan ready",
};

export function Sidebar({
  project,
  projects,
  changes,
  view,
  system,
  onProjectDeleted,
}: {
  project: Project;
  projects: Project[];
  changes: Resource<ChangeSummary[]>;
  view: View;
  system: SystemStatus;
  onProjectDeleted: () => void;
}) {
  const [isDeleting, setIsDeleting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const startChange = async () => {
    setError(null);
    try {
      const change = await api.createChange(project.id);
      goTo(project.id, { name: "change", changeId: change.id });
      await changes.reload();
    } catch (reason) {
      setError(errorText(reason));
    }
  };

  return (
    <nav aria-label="Project" className="flex h-full flex-col px-3 py-4">
      <a href={PROJECTS_HREF} className="mx-2 mb-4 inline-flex items-center gap-2 self-start text-[1.0625rem] font-bold">
        <img src="/icon.svg" alt="" className="size-6" />
        Planwright
      </a>
      <div className="mb-3 flex items-center gap-1">
        <select
          aria-label="Project"
          value={project.id}
          onChange={(event) => goTo(Number(event.target.value) || null)}
          className="h-9 min-w-0 flex-1 truncate rounded-lg border border-control/60 bg-raised px-2 text-sm font-medium"
        >
          {projects.map((candidate) => (
            <option key={candidate.id} value={candidate.id}>
              {candidate.name}
            </option>
          ))}
          <option value="">All projects</option>
        </select>
        <IconButton label="Delete project" onClick={() => setIsDeleting(true)}>
          <Trash2 className="size-4" aria-hidden />
        </IconButton>
      </div>
      <NavLink href={hrefTo(project.id, { name: "documents" })} isCurrent={view.name === "documents"}>
        <FileText className="size-4 shrink-0" aria-hidden />
        Documents
      </NavLink>
      <NavLink href={hrefTo(project.id, { name: "ask" })} isCurrent={view.name === "ask"}>
        <MessagesSquare className="size-4 shrink-0" aria-hidden />
        Ask
      </NavLink>

      <h2 className="mt-6 mb-2 px-2.5 text-sm font-semibold text-quiet">Changes</h2>
      <Button variant="primary" onClick={() => void startChange()} className="mb-2">
        <Plus className="size-4" aria-hidden />
        New change
      </Button>
      {(error ?? changes.error) && <Notice>{error ?? changes.error}</Notice>}
      <ul className="-mx-1 min-h-0 flex-1 overflow-y-auto px-1 py-1">
        {changes.data?.map((change) => (
          <li key={change.id}>
            <NavLink
              href={hrefTo(project.id, { name: "change", changeId: change.id })}
              isCurrent={view.name === "change" && view.changeId === change.id}
            >
              <span className="min-w-0">
                <span className="block truncate">{change.title}</span>
                <span className="block text-[0.8125rem] font-normal text-quiet">{STATUS_TEXT[change.status]}</span>
              </span>
            </NavLink>
          </li>
        ))}
      </ul>
      <p className="border-t border-line px-2.5 pt-3 text-[0.8125rem] text-quiet">
        {system.is_local ? "Runs on this computer" : "Sends sections to OpenRouter"}
        <span className="block truncate" title={system.planner_model}>
          {system.planner_model}
        </span>
      </p>
      <SignOutButton className="mt-2 justify-start px-2.5" />
      {isDeleting && (
        <ConfirmDialog
          title={`Delete ${project.name}?`}
          action="Delete project"
          onClose={() => setIsDeleting(false)}
          onConfirm={() =>
            void api.deleteProject(project.id).then(onProjectDeleted, (reason) => setError(errorText(reason)))
          }
        >
          Its documents, changes and plans are removed from Planwright. Your original files are not touched.
        </ConfirmDialog>
      )}
    </nav>
  );
}

function NavLink({ href, isCurrent, children }: { href: string; isCurrent: boolean; children: ReactNode }) {
  return (
    <a
      href={href}
      aria-current={isCurrent ? "page" : undefined}
      className="flex min-h-9 items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-sm font-medium transition-colors hover:bg-hover aria-[current=page]:bg-tint aria-[current=page]:text-accent"
    >
      {children}
    </a>
  );
}
