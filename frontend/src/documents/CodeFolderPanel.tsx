import { FolderGit2 } from "lucide-react";
import { useState } from "react";
import { api, type SystemStatus } from "../api/client";
import { errorText, useResource } from "../app/useResource";
import { Button, Notice } from "../ui/controls";

/** Connects the project's code, so plans are checked against what is really built. */
export function CodeFolderPanel({ projectId, system }: { projectId: number; system: SystemStatus }) {
  const folder = useResource(`code-${projectId}`, () => api.codeFolder(projectId));
  const [path, setPath] = useState("");
  const [isWorking, setIsWorking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async (action: () => Promise<unknown>) => {
    setIsWorking(true);
    setError(null);
    try {
      await action();
      await folder.reload();
    } catch (reason) {
      setError(errorText(reason));
    } finally {
      setIsWorking(false);
    }
  };
  const disconnect = (
    <Button disabled={isWorking} onClick={() => void run(() => api.disconnectCode(projectId))}>
      Disconnect
    </Button>
  );

  return (
    <section className="mt-12">
      <h2 className="text-lg font-semibold">Code folder</h2>
      <p className="mt-1 max-w-prose text-quiet">
        New plans are compared with this code: what the documents describe but the code lacks is pointed out, and file
        paths are checked. The folder is only read.{" "}
        {system.is_local
          ? "Nothing leaves this computer."
          : "File paths and names such as functions and tables are sent to OpenRouter, but not the code itself."}
      </p>
      <div className="mt-4">
        {folder.error && <Notice action={disconnect}>{folder.error}</Notice>}
        {folder.data && (
          <div className="flex flex-wrap items-center gap-3 border-y border-line py-2.5">
            <FolderGit2 className="size-4.5 shrink-0 text-quiet" aria-hidden />
            <span className="min-w-0 flex-1 font-medium break-all">{folder.data.path}</span>
            <span className="text-sm text-quiet tabular-nums">
              {folder.data.file_count.toLocaleString()} files, {folder.data.name_count.toLocaleString()} names
            </span>
            {disconnect}
          </div>
        )}
        {!folder.data && !folder.error && (
          <form
            className="flex flex-wrap items-end gap-2"
            onSubmit={(event) => {
              event.preventDefault();
              void run(() => api.connectCode(projectId, path));
            }}
          >
            <label className="min-w-56 flex-1 text-sm font-semibold">
              Full path on this computer
              <input
                required
                value={path}
                onChange={(event) => setPath(event.target.value)}
                placeholder="~/Projects/my-app"
                spellCheck={false}
                autoCapitalize="off"
                className="mt-1.5 block h-10 w-full rounded-lg border border-control/70 bg-raised px-3 text-base font-normal placeholder:text-quiet"
              />
            </label>
            <Button type="submit" disabled={isWorking || !path.trim()} className="h-10">
              {isWorking ? "Reading" : "Connect folder"}
            </Button>
          </form>
        )}
        {error && (
          <div className="mt-3">
            <Notice>{error}</Notice>
          </div>
        )}
      </div>
    </section>
  );
}
