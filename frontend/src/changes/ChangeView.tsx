import { AssistantRuntimeProvider, useLocalRuntime } from "@assistant-ui/react";
import { Trash2 } from "lucide-react";
import { useMemo, useState } from "react";
import { api, type Change, type Section, type Stage } from "../api/client";
import { useResource } from "../app/useResource";
import { createChangeAdapter, type ChangeRunInput } from "../chat/adapters";
import { Thread, Working } from "../chat/Thread";
import { Button, ConfirmDialog, EmptyState, IconButton, LoadingLines, Notice } from "../ui/controls";
import { CoverageStrip, type CellState } from "./CoverageStrip";
import { DesignPanel, ImpactPanel, PlanPanel, PromptPanel } from "./panels";
import { Questions } from "./Questions";
import { TabList } from "../ui/TabList";

const TABS = ["Conversation", "Impact", "Plan", "Design", "Prompt"] as const;
type Tab = (typeof TABS)[number];

type Run = { stage: Stage; done: number; total: number; checked: Set<number>; affected: Set<number> };
const NEW_RUN: Run = { stage: "scan", done: 0, total: 0, checked: new Set(), affected: new Set() };

const STAGE_TEXT: Record<Stage, string> = {
  map: "Reading sections",
  scan: "Checking every section against the change",
  code: "Comparing the documents with your code",
  analyse: "Working out what changes and what is missing",
  plan: "Writing the plan",
  design: "Drawing the interface",
};

const PLACEHOLDERS: Record<Change["status"], string> = {
  draft: "Describe the change",
  needs_answers: "Or answer in your own words",
  planned: "Adjust the plan",
};

function savedCells(change: Change): Map<number, CellState> {
  const { coverage, section_ids: sectionIds = [] } = change.state;
  if (!coverage) return new Map();
  const cells = new Map<number, CellState>(sectionIds.map((id) => [id, "checked"]));
  for (const impact of coverage.affected) cells.set(impact.section_id, impact.level);
  for (const id of coverage.unchecked_ids) cells.set(id, "failed");
  return cells;
}

/** While scanning, the level is not saved yet, so affected sections show as "could be affected". */
function liveCells(run: Run): Map<number, CellState> {
  return new Map([...run.checked].map((id) => [id, run.affected.has(id) ? "indirect" : "checked"]));
}

export function ChangeView(props: { changeId: number; projectId: number; onChanged: () => void; onDeleted: () => void }) {
  const change = useResource(`change-${props.changeId}`, () => api.change(props.changeId));
  const sections = useResource(`sections-${props.projectId}`, () => api.sections(props.projectId));
  const error = change.error ?? sections.error;
  if (error) {
    return (
      <div className="p-6">
        <Notice>{error}</Notice>
      </div>
    );
  }
  if (!change.data || !sections.data) return <LoadingLines label="Loading change" />;
  return <ChangeWorkspace {...props} change={change.data} sections={sections.data} reload={change.reload} />;
}

function ChangeWorkspace({
  change,
  sections,
  projectId,
  reload,
  onChanged,
  onDeleted,
}: {
  change: Change;
  sections: Section[];
  projectId: number;
  reload: () => Promise<void>;
  onChanged: () => void;
  onDeleted: () => void;
}) {
  const [run, setRun] = useState<Run | null>(null);
  const [hasFailed, setHasFailed] = useState(false);
  const [tab, setTab] = useState<Tab>("Conversation");
  const [isDeleting, setIsDeleting] = useState(false);
  const { state, status, prompt } = change;

  // Created once per change: a new adapter would drop the conversation.
  const adapter = useMemo(
    () =>
      createChangeAdapter(change.id, (event) => {
        if (event.type === "started") {
          setHasFailed(false);
          setRun(NEW_RUN);
        } else if (event.type === "progress") {
          setRun((current) => {
            const { checked, affected } = current ?? NEW_RUN;
            return {
              ...event,
              checked: checked.union(new Set(event.checked_ids)),
              affected: affected.union(new Set(event.affected_ids)),
            };
          });
        } else if (event.type === "changed" || event.type === "ended") {
          if (event.type === "ended") {
            setRun(null);
            setHasFailed(event.error !== null);
          }
          void reload();
          onChanged();
        }
      }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [change.id],
  );
  const [initialMessages] = useState(change.messages);
  const runtime = useLocalRuntime(adapter, { initialMessages });

  const cells = run?.stage === "scan" ? liveCells(run) : savedCells(change);
  const isStopped = !run && ((status === "draft" && state.request !== "") || hasFailed);
  // On wide screens the conversation has its own column, so the first artifact tab takes its place.
  const wideTab: Tab = tab === "Conversation" ? (prompt ? "Plan" : "Impact") : tab;

  const submitAnswers = (answers: Record<string, string>) => {
    const text = (state.analysis?.questions ?? [])
      .map((question) => `${question.question}\n\n**${answers[question.id]?.trim() || question.recommended}**`)
      .join("\n\n");
    runtime.thread.append({
      role: "user",
      content: [{ type: "text", text }],
      runConfig: { custom: { answers } satisfies ChangeRunInput },
    });
  };

  const continueRun = () => {
    const lastUserMessage = runtime.thread.getState().messages.findLast((message) => message.role === "user");
    // A finished plan means a revision failed, so its message is sent again.
    const input: ChangeRunInput = { isContinuing: status !== "planned" };
    runtime.thread.startRun({ parentId: lastUserMessage?.id ?? null, runConfig: { custom: input } });
  };

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <div className="flex h-full min-h-0 flex-col">
        <header className="border-b border-line px-5 pt-4 pb-3.5">
          <div className="mb-3 flex items-start justify-between gap-3">
            <h1 className="text-xl font-semibold">{change.title}</h1>
            <IconButton label="Delete change" disabled={run !== null} onClick={() => setIsDeleting(true)}>
              <Trash2 className="size-4" aria-hidden />
            </IconButton>
          </div>
          <CoverageStrip projectId={projectId} sections={sections} states={cells} />
        </header>

        <div className="flex min-h-0 flex-1">
          <div
            className={`min-w-0 flex-1 xl:block xl:max-w-[30rem] xl:flex-none xl:basis-[42%] xl:border-r xl:border-line ${tab === "Conversation" ? "" : "hidden"}`}
          >
            <MobileTabs tab={tab} onSelect={setTab} />
            <div className="h-[calc(100%-2.875rem)] xl:h-full">
              <Thread
                placeholder={PLACEHOLDERS[status]}
                progress={
                  run && (
                    <Working>
                      {STAGE_TEXT[run.stage]}
                      {run.total > 0 && (
                        <span className="tabular-nums">
                          {run.done} of {run.total}
                        </span>
                      )}
                    </Working>
                  )
                }
                empty={
                  <div className="my-auto">
                    <h2 className="text-lg font-semibold">What should change?</h2>
                    <p className="mt-2 text-quiet">
                      Say what you want and why, in your own words. All {sections.length} sections are checked, then you
                      are asked only about what the documents leave open.
                    </p>
                  </div>
                }
                footer={
                  !run && (
                    <>
                      {isStopped && (
                        <div className="flex flex-wrap items-center gap-3">
                          <Button onClick={continueRun}>{status === "planned" ? "Try again" : "Continue"}</Button>
                          {status !== "planned" && <span className="text-sm text-quiet">Finished steps are kept.</span>}
                        </div>
                      )}
                      {status === "needs_answers" && state.analysis && (
                        <Questions questions={state.analysis.questions} onSubmit={submitAnswers} />
                      )}
                    </>
                  )
                }
              />
            </div>
          </div>

          <div className={`min-w-0 flex-1 flex-col xl:flex ${tab === "Conversation" ? "hidden" : "flex"}`}>
            <div className="xl:hidden">
              <MobileTabs tab={tab} onSelect={setTab} />
            </div>
            <div className="hidden xl:block">
              <TabList label="Change" tabs={TABS.slice(1)} selected={wideTab} onSelect={setTab} />
            </div>
            <div role="tabpanel" aria-label={wideTab} tabIndex={0} className="min-h-0 flex-1 overflow-y-auto px-6 py-6">
              <Artifact tab={wideTab} change={change} prompt={prompt} sections={sections} projectId={projectId} />
            </div>
          </div>
        </div>
      </div>
      {isDeleting && (
        <ConfirmDialog
          title="Delete this change?"
          action="Delete change"
          onClose={() => setIsDeleting(false)}
          onConfirm={() => void api.deleteChange(change.id).then(onDeleted)}
        >
          The conversation, plan and prompt are removed. Your documents stay.
        </ConfirmDialog>
      )}
    </AssistantRuntimeProvider>
  );
}

function Artifact({
  tab,
  change,
  prompt,
  sections,
  projectId,
}: {
  tab: Tab;
  change: Change;
  prompt: string | null;
  sections: Section[];
  projectId: number;
}) {
  const { state } = change;
  if (tab === "Impact") return <ImpactPanel state={state} sections={sections} projectId={projectId} />;
  if (!state.plan || !prompt) {
    return (
      <EmptyState title="Not written yet">
        {change.status === "needs_answers"
          ? "Answer the questions in the conversation and the plan is written next."
          : "This fills in once the change has been checked and your questions are answered."}
      </EmptyState>
    );
  }
  if (tab === "Design") return <DesignPanel plan={state.plan} html={state.design_html ?? null} />;
  if (tab === "Prompt") return <PromptPanel prompt={prompt} title={change.title} />;
  return <PlanPanel plan={state.plan} code={state.code ?? null} sources={state.sources ?? []} />;
}

function MobileTabs({ tab, onSelect }: { tab: Tab; onSelect: (tab: Tab) => void }) {
  return (
    <div className="xl:hidden">
      <TabList label="Change" tabs={TABS} selected={tab} onSelect={onSelect} />
    </div>
  );
}
