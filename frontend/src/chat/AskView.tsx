import { AssistantRuntimeProvider, ThreadPrimitive, useLocalRuntime } from "@assistant-ui/react";
import { useMemo } from "react";
import { createAskAdapter } from "./adapters";
import { Thread, Working } from "./Thread";

const EXAMPLES = [
  "What are the main features?",
  "Which rules limit what a user can do?",
  "Where do these documents disagree?",
];

export function AskView({ projectId }: { projectId: number }) {
  const runtime = useLocalRuntime(useMemo(() => createAskAdapter(projectId), [projectId]));
  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <Thread
        canRetry
        placeholder="Ask about this project"
        progress={<Working>Reading the closest sections</Working>}
        empty={
          <div className="my-auto">
            <h1 className="text-2xl font-semibold">Ask the documents</h1>
            <p className="mt-2 max-w-prose text-quiet">
              Answers come from the closest matching sections and link to them. To check every section, plan a change
              instead.
            </p>
            <div className="mt-6 flex flex-col items-start gap-2">
              {EXAMPLES.map((example) => (
                <ThreadPrimitive.Suggestion
                  key={example}
                  prompt={example}
                  send
                  className="rounded-lg border border-line px-3.5 py-2 text-left transition-colors hover:border-control hover:bg-hover"
                >
                  {example}
                </ThreadPrimitive.Suggestion>
              ))}
            </div>
          </div>
        }
      />
    </AssistantRuntimeProvider>
  );
}
