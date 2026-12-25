import { useState } from "react";
import { api, type Project } from "../api/client";
import { Button, Notice } from "../ui/controls";
import { hrefTo } from "./route";
import { SignOutButton } from "./SignOutButton";
import { errorText } from "./useResource";

export function Welcome({ projects, onOpen }: { projects: Project[]; onOpen: (project: Project) => Promise<void> }) {
  const [name, setName] = useState("");
  const [isWorking, setIsWorking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const sample = projects.find((project) => project.is_sample);

  const open = async (create: () => Promise<Project>) => {
    setIsWorking(true);
    setError(null);
    try {
      await onOpen(await create());
    } catch (reason) {
      setError(errorText(reason));
    } finally {
      setIsWorking(false);
    }
  };

  return (
    <main className="mx-auto flex min-h-full max-w-2xl flex-col justify-center px-6 py-12">
      <div className="mb-8 flex items-center justify-between">
        <a href="#" className="inline-flex items-center gap-2.5 text-lg font-bold">
          <img src="/icon.svg" alt="" className="size-7" />
          Planwright
        </a>
        <SignOutButton />
      </div>
      <h1 className="text-3xl leading-tight font-semibold">Start with a project</h1>
      <p className="mt-3 max-w-prose text-quiet">
        Create one, add its documents and connect its code folder. Then describe the first change.
      </p>
      <form
        className="mt-8 flex flex-wrap items-end gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          void open(() => api.createProject(name));
        }}
      >
        <label className="min-w-56 flex-1 text-sm font-semibold">
          Project name
          <input
            autoFocus
            required
            maxLength={80}
            value={name}
            onChange={(event) => setName(event.target.value)}
            className="mt-1.5 block h-10 w-full rounded-lg border border-control/70 bg-raised px-3 text-base font-normal"
          />
        </label>
        <Button type="submit" variant="primary" disabled={isWorking || !name.trim()} className="h-10">
          Create project
        </Button>
        {!sample && (
          <Button disabled={isWorking} onClick={() => void open(api.createSample)} className="h-10">
            Open a finished sample
          </Button>
        )}
      </form>
      {error && (
        <div className="mt-4">
          <Notice>{error}</Notice>
        </div>
      )}
      {projects.length > 0 && (
        <section className="mt-10">
          <h2 className="mb-2 font-semibold">Your projects</h2>
          <ul className="divide-y divide-line border-y border-line">
            {projects.map((project) => (
              <li key={project.id}>
                <a
                  href={hrefTo(project.id, { name: "documents" })}
                  className="flex min-h-12 items-center justify-between gap-4 px-2 font-medium hover:bg-hover"
                >
                  {project.name}
                  <time dateTime={project.created_at} className="text-sm font-normal text-quiet">
                    {new Date(project.created_at).toLocaleDateString(undefined, { dateStyle: "medium" })}
                  </time>
                </a>
              </li>
            ))}
          </ul>
        </section>
      )}
    </main>
  );
}
