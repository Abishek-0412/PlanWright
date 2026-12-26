import {
  ActionBarPrimitive,
  AuiIf,
  ComposerPrimitive,
  ErrorPrimitive,
  MessagePrimitive,
  ThreadPrimitive,
  useAuiState,
} from "@assistant-ui/react";
import { MarkdownTextPrimitive } from "@assistant-ui/react-markdown";
import { ArrowDown, ArrowUp, Check, Copy, RotateCcw, Square } from "lucide-react";
import type { ComponentPropsWithoutRef, ReactNode } from "react";
import remarkGfm from "remark-gfm";
import type { AnswerUsage, Source } from "../api/client";
import { SourceLinks, useOpenSource } from "../ui/SourceViewer";

const CITATION_HREF = "#cited-";
const linkCitations = (text: string) => text.replace(/\[(\d+)\](?!\()/g, `[$1](${CITATION_HREF}$1)`);

const useMessageSources = () =>
  useAuiState((state) => state.message.metadata.custom.sources as Source[] | undefined);

function CitationLink({ href = "", children, ...props }: ComponentPropsWithoutRef<"a">) {
  const sources = useMessageSources();
  const openSource = useOpenSource();
  if (!href.startsWith(CITATION_HREF)) {
    return (
      <a href={href} target="_blank" rel="noreferrer" className="text-accent underline underline-offset-2" {...props}>
        {children}
      </a>
    );
  }
  const source = sources?.[Number(href.slice(CITATION_HREF.length)) - 1];
  if (!source) return null;
  return (
    <button
      type="button"
      onClick={() => openSource(source)}
      aria-label={`Source: ${source.heading}`}
      className="mx-0.5 inline-flex min-w-5 justify-center rounded bg-tint px-1 text-xs leading-5 font-semibold text-accent hover:bg-hover"
    >
      {children}
    </button>
  );
}

function MarkdownText() {
  return (
    <MarkdownTextPrimitive
      remarkPlugins={[remarkGfm]}
      preprocess={linkCitations}
      components={{ a: CitationLink }}
      className="prose-text"
    />
  );
}

function UserMessage() {
  return (
    <MessagePrimitive.Root className="ml-auto max-w-[88%] rounded-xl bg-tint px-4 py-2.5">
      <MessagePrimitive.Parts components={{ Text: MarkdownText }} />
    </MessagePrimitive.Root>
  );
}

function AssistantMessage({ progress, canRetry }: { progress: ReactNode; canRetry: boolean }) {
  const isRunning = useAuiState((state) => state.message.status?.type === "running");
  const sources = useMessageSources();
  const usage = useAuiState((state) => state.message.metadata.custom.usage as AnswerUsage | undefined);
  return (
    <MessagePrimitive.Root className="group">
      <MessagePrimitive.Parts components={{ Text: MarkdownText }} />
      {isRunning && <div className="mt-3 first:mt-0">{progress}</div>}
      {!isRunning && sources && (
        <div className="mt-3">
          <SourceLinks sources={sources} />
        </div>
      )}
      <MessagePrimitive.Error>
        <ErrorPrimitive.Root className="mt-2 rounded-lg bg-danger-tint px-3.5 py-2.5 text-sm text-danger">
          <ErrorPrimitive.Message />
        </ErrorPrimitive.Root>
      </MessagePrimitive.Error>
      {canRetry && (
        <ActionBarPrimitive.Root hideWhenRunning className="mt-1.5 -ml-2 flex gap-1 text-[0.8125rem] text-quiet">
          <ActionBarPrimitive.Copy className="group/copy inline-flex min-h-8 items-center gap-1.5 rounded-md px-2 hover:bg-hover hover:text-ink">
            <Copy className="size-3.5 group-data-copied/copy:hidden" aria-hidden />
            <Check className="hidden size-3.5 group-data-copied/copy:block" aria-hidden />
            Copy
          </ActionBarPrimitive.Copy>
          <ActionBarPrimitive.Reload className="inline-flex min-h-8 items-center gap-1.5 rounded-md px-2 hover:bg-hover hover:text-ink">
            <RotateCcw className="size-3.5" aria-hidden />
            Try again
          </ActionBarPrimitive.Reload>
          {usage && (
            <span className="ml-auto self-center" title={`${usage.input_tokens} tokens sent, ${usage.output_tokens} received`}>
              {usage.seconds} s, {(usage.input_tokens + usage.output_tokens).toLocaleString()} tokens
            </span>
          )}
        </ActionBarPrimitive.Root>
      )}
    </MessagePrimitive.Root>
  );
}

export function Thread({
  empty,
  placeholder,
  progress,
  footer,
  canRetry = false,
}: {
  empty: ReactNode;
  placeholder: string;
  progress: ReactNode;
  footer?: ReactNode;
  canRetry?: boolean;
}) {
  return (
    <ThreadPrimitive.Root className="flex h-full min-h-0 flex-col">
      <ThreadPrimitive.Viewport className="flex min-h-0 flex-1 flex-col overflow-y-auto">
        <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-6 px-5 py-6">
          <AuiIf condition={(state) => state.thread.isEmpty}>{empty}</AuiIf>
          <ThreadPrimitive.Messages>
            {({ message }) =>
              message.role === "user" ? <UserMessage /> : <AssistantMessage progress={progress} canRetry={canRetry} />
            }
          </ThreadPrimitive.Messages>
          {footer}
        </div>
        <ThreadPrimitive.ViewportFooter className="sticky bottom-0 mx-auto w-full max-w-3xl bg-page px-5 pb-5">
          <ThreadPrimitive.ScrollToBottom
            aria-label="Scroll to the latest message"
            className="absolute -top-11 left-1/2 flex size-9 -translate-x-1/2 items-center justify-center rounded-full border border-line bg-raised text-quiet shadow-[0_2px_8px_rgb(0_0_0/0.1)] hover:text-ink disabled:hidden"
          >
            <ArrowDown className="size-4" aria-hidden />
          </ThreadPrimitive.ScrollToBottom>
          <ComposerPrimitive.Root className="flex items-end gap-2 rounded-xl border border-control/70 bg-raised p-2 transition-colors focus-within:border-accent">
            <ComposerPrimitive.Input
              aria-label={placeholder}
              placeholder={placeholder}
              rows={1}
              autoFocus
              className="max-h-52 min-h-9 flex-1 resize-none bg-transparent px-2 py-1.5 outline-none placeholder:text-quiet"
            />
            <AuiIf condition={(state) => !state.thread.isRunning}>
              <ComposerPrimitive.Send
                aria-label="Send"
                className="inline-flex size-9 shrink-0 items-center justify-center rounded-lg bg-accent text-on-accent transition-colors hover:bg-accent-strong disabled:bg-hover disabled:text-quiet"
              >
                <ArrowUp className="size-4.5" aria-hidden />
              </ComposerPrimitive.Send>
            </AuiIf>
            <AuiIf condition={(state) => state.thread.isRunning}>
              <ComposerPrimitive.Cancel className="inline-flex h-9 shrink-0 items-center gap-2 rounded-lg border border-control/60 px-3 text-sm font-semibold hover:bg-hover">
                <Square className="size-3 fill-current" aria-hidden />
                Stop
              </ComposerPrimitive.Cancel>
            </AuiIf>
          </ComposerPrimitive.Root>
        </ThreadPrimitive.ViewportFooter>
      </ThreadPrimitive.Viewport>
    </ThreadPrimitive.Root>
  );
}

export function Working({ children }: { children: ReactNode }) {
  return (
    <p role="status" className="flex items-center gap-2.5 text-sm text-quiet">
      <span className="size-2 animate-pulse rounded-full bg-accent" aria-hidden />
      {children}
    </p>
  );
}
