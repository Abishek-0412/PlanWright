import { useSyncExternalStore } from "react";

export type View = { name: "documents" } | { name: "ask" } | { name: "change"; changeId: number };
export type Route = { projectId: number | null; view: View };

export const PROJECTS_HREF = "#/projects";

const subscribe = (onChange: () => void) => {
  window.addEventListener("hashchange", onChange);
  return () => window.removeEventListener("hashchange", onChange);
};

function parse(hash: string): Route {
  const [projectId, name, changeId] = hash.replace(/^#\/?/, "").split("/");
  const view: View =
    name === "change" && Number(changeId)
      ? { name, changeId: Number(changeId) }
      : { name: name === "ask" ? "ask" : "documents" };
  return { projectId: Number(projectId) || null, view };
}

const useHash = () => useSyncExternalStore(subscribe, () => window.location.hash);

export const useRoute = (): Route => parse(useHash());

/** App addresses start with "#/". Anything else, such as "#faq", belongs to the home page. */
export const useIsHome = (): boolean => !useHash().startsWith("#/");

export function hrefTo(projectId: number, view: View): string {
  return `#/${projectId}/${view.name}${view.name === "change" ? `/${view.changeId}` : ""}`;
}

export function goTo(projectId: number | null, view: View = { name: "documents" }): void {
  window.location.hash = projectId === null ? PROJECTS_HREF : hrefTo(projectId, view);
}
