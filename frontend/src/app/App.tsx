import { Menu, X } from "lucide-react";
import { useState } from "react";
import { api, type Project } from "../api/client";
import { ChangeView } from "../changes/ChangeView";
import { AskView } from "../chat/AskView";
import { DocumentsView } from "../documents/DocumentsView";
import { IconButton, LoadingLines, Notice } from "../ui/controls";
import { SourceViewerProvider } from "../ui/SourceViewer";
import { goTo, useRoute } from "./route";
import { Sidebar } from "./Sidebar";
import { useResource } from "./useResource";
import { Welcome } from "./Welcome";

export function App() {
  const { projectId, view } = useRoute();
  const system = useResource("system", api.status);
  const projects = useResource("projects", api.projects);
  const changes = useResource(`changes-${projectId}`, async () => (projectId ? api.changes(projectId) : []));
  const [isMenuOpen, setIsMenuOpen] = useState(false);

  const error = system.error ?? projects.error;
  if (error) {
    return (
      <main className="mx-auto max-w-lg p-8">
        <Notice>{error}</Notice>
      </main>
    );
  }
  if (!system.data || !projects.data) return <LoadingLines label="Loading Planwright" />;

  const openProject = async (project: Project) => {
    await projects.reload();
    goTo(project.id);
  };
  const project = projects.data.find((candidate) => candidate.id === projectId);
  if (!project) return <Welcome projects={projects.data} onOpen={openProject} />;

  const viewKey = view.name === "change" ? `change-${view.changeId}` : `${view.name}-${project.id}`;
  return (
    <SourceViewerProvider>
      <div className="flex h-full">
        <div
          className={`fixed inset-y-0 left-0 z-20 w-68 shrink-0 bg-rail lg:static lg:block ${isMenuOpen ? "shadow-[8px_0_32px_rgb(0_0_0/0.18)]" : "hidden"}`}
          onClick={(event) => {
            if ((event.target as HTMLElement).closest("a")) setIsMenuOpen(false);
          }}
        >
          <Sidebar
            project={project}
            projects={projects.data}
            changes={changes}
            view={view}
            system={system.data}
            onProjectDeleted={() => {
              goTo(null);
              void projects.reload();
            }}
          />
        </div>
        <div className="flex min-w-0 flex-1 flex-col">
          <div className="flex items-center gap-2 border-b border-line px-3 py-1.5 lg:hidden">
            <IconButton
              label={isMenuOpen ? "Close menu" : "Open menu"}
              aria-expanded={isMenuOpen}
              onClick={() => setIsMenuOpen(!isMenuOpen)}
              className={isMenuOpen ? "ml-68" : ""}
            >
              {isMenuOpen ? <X className="size-5" aria-hidden /> : <Menu className="size-5" aria-hidden />}
            </IconButton>
            <span className="truncate font-semibold">{project.name}</span>
          </div>
          {system.data.problem && (
            <div className="px-5 pt-4">
              <Notice>{system.data.problem}</Notice>
            </div>
          )}
          <main key={viewKey} className="min-h-0 flex-1">
            {view.name === "documents" && (
              <DocumentsView project={project} system={system.data} onChanged={() => void changes.reload()} />
            )}
            {view.name === "ask" && <AskView projectId={project.id} />}
            {view.name === "change" && (
              <ChangeView
                changeId={view.changeId}
                projectId={project.id}
                onChanged={() => void changes.reload()}
                onDeleted={() => {
                  goTo(project.id);
                  void changes.reload();
                }}
              />
            )}
          </main>
        </div>
      </div>
    </SourceViewerProvider>
  );
}
