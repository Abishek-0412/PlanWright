import type { components } from "./schema";
import { setAccess, type Access } from "./session";

type Schemas = components["schemas"];
export type Project = Schemas["Project"];
export type Document = Schemas["Document"];
export type Section = Schemas["SectionOut"];
export type SectionText = Schemas["Section"];
export type Source = Schemas["SourceSnapshot"];
export type Change = Schemas["ChangeDetail"];
export type ChangeSummary = Schemas["ChangeSummary"];
export type ChatMessage = Schemas["ChangeMessage"];
export type Plan = Schemas["BuildPlan"];
export type SystemStatus = Schemas["SystemStatus"];
export type ItemKind = Section["items"][number]["kind"];
export type CodeFolder = Schemas["CodeFolderOut"];
export type CodeCheck = Schemas["CodeCheck"];
export type Stage = "map" | "scan" | "code" | "analyse" | "plan" | "design";

export type AnswerUsage = { seconds: number; input_tokens: number; output_tokens: number };

/** Mirrors backend services/events.py. Streams are not described by OpenAPI. */
export type JobEvent =
  | { type: "text"; delta: string }
  | { type: "sources"; sources: Source[] }
  | ({ type: "usage" } & AnswerUsage)
  | {
      type: "progress";
      stage: Stage;
      done: number;
      total: number;
      checked_ids: number[];
      affected_ids: number[];
    }
  | { type: "changed" }
  | { type: "error"; message: string };

const UNREACHABLE = "Planwright's server is not responding. Check that it is running, then try again.";

async function send(path: string, init?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, init);
  } catch (error) {
    if (init?.signal?.aborted) throw error;
    throw new Error(UNREACHABLE);
  }
  if (response.ok) return response;
  if (response.status === 401) setAccess("signed_out");
  const body: unknown = await response.json().catch(() => null);
  const detail = body && typeof body === "object" && "detail" in body ? body.detail : null;
  throw new Error(typeof detail === "string" ? detail : UNREACHABLE);
}

const jsonBody = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

const read = async <T>(path: string, init?: RequestInit): Promise<T> => (await send(path, init)).json();

export const api = {
  session: () => read<{ access: Access }>("/session"),
  signIn: (password: string) => read<{ access: Access }>("/session", jsonBody("POST", { password })),
  signOut: () => send("/session", { method: "DELETE" }),
  status: () => read<SystemStatus>("/status"),
  projects: () => read<Project[]>("/projects"),
  createProject: (name: string) => read<Project>("/projects", jsonBody("POST", { name })),
  createSample: () => read<Project>("/projects/sample", { method: "POST" }),
  deleteProject: (id: number) => send(`/projects/${id}`, { method: "DELETE" }),
  documents: (projectId: number) => read<Document[]>(`/projects/${projectId}/documents`),
  uploadDocument: (projectId: number, file: File) => {
    const body = new FormData();
    body.append("file", file);
    return read<Document>(`/projects/${projectId}/documents`, { method: "POST", body });
  },
  deleteDocument: (id: number) => send(`/documents/${id}`, { method: "DELETE" }),
  codeFolder: (projectId: number) => read<CodeFolder | null>(`/projects/${projectId}/code`),
  connectCode: (projectId: number, path: string) =>
    read<CodeFolder>(`/projects/${projectId}/code`, jsonBody("PUT", { path })),
  disconnectCode: (projectId: number) => send(`/projects/${projectId}/code`, { method: "DELETE" }),
  sections: (projectId: number) => read<Section[]>(`/projects/${projectId}/sections`),
  section: (projectId: number, id: number) => read<SectionText>(`/projects/${projectId}/sections/${id}`),
  changes: (projectId: number) => read<ChangeSummary[]>(`/projects/${projectId}/changes`),
  createChange: (projectId: number) => read<Change>(`/projects/${projectId}/changes`, { method: "POST" }),
  change: (id: number) => read<Change>(`/changes/${id}`),
  deleteChange: (id: number) => send(`/changes/${id}`, { method: "DELETE" }),
};

/** Runs a server job and yields its events. An error event is thrown. */
export async function* streamJob(
  path: string,
  body: unknown,
  signal?: AbortSignal,
): AsyncGenerator<Exclude<JobEvent, { type: "error" }>, void> {
  const response = await send(path, { ...jsonBody("POST", body), signal });
  if (!response.body) throw new Error(UNREACHABLE);
  let buffer = "";
  for await (const text of response.body.pipeThrough(new TextDecoderStream())) {
    const lines = (buffer + text).split("\n");
    buffer = lines.pop() ?? "";
    for (const line of lines) {
      const event = JSON.parse(line) as JobEvent;
      if (event.type === "error") throw new Error(event.message);
      yield event;
    }
  }
}
