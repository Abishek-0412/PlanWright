import type { ChatModelAdapter, ThreadMessage } from "@assistant-ui/react";
import { streamJob, type AnswerUsage, type JobEvent, type Source } from "../api/client";

const textOf = (message: ThreadMessage) =>
  message.content.map((part) => (part.type === "text" ? part.text : "")).join("");

const textContent = (text: string) => [{ type: "text" as const, text }];

/** Answers questions about a project. Sources travel in the message's custom metadata. */
export function createAskAdapter(projectId: number): ChatModelAdapter {
  return {
    async *run({ messages, abortSignal }) {
      const body = {
        messages: messages
          .filter((message) => message.role !== "system")
          .map((message) => ({ role: message.role, content: textOf(message) }))
          .filter((message) => message.content),
      };
      let text = "";
      // Each update replaces the custom metadata, so the sources are sent again with the usage.
      const custom: { sources?: Source[]; usage?: AnswerUsage } = {};
      for await (const event of streamJob(`/projects/${projectId}/chat`, body, abortSignal)) {
        if (event.type === "sources") custom.sources = event.sources;
        if (event.type === "usage") custom.usage = event;
        if (event.type === "sources" || event.type === "usage") yield { metadata: { custom: { ...custom } } };
        if (event.type !== "text") continue;
        text += event.delta;
        yield { content: textContent(text) };
      }
    },
  };
}

/** What a run sends besides the typed message. */
export type ChangeRunInput = { answers?: Record<string, string>; isContinuing?: boolean };

/** Runs the planner. Everything except its text is reported through onEvent. */
export function createChangeAdapter(
  changeId: number,
  onEvent: (event: JobEvent | { type: "started" } | { type: "ended"; error: unknown }) => void,
): ChatModelAdapter {
  return {
    async *run({ messages, runConfig, abortSignal }) {
      const { answers, isContinuing } = (runConfig.custom ?? {}) as ChangeRunInput;
      const lastMessage = messages.at(-1);
      const body = isContinuing
        ? {}
        : answers
          ? { answers }
          : { message: lastMessage ? textOf(lastMessage) : "" };
      onEvent({ type: "started" });
      let failure: unknown = null;
      try {
        let text = "";
        for await (const event of streamJob(`/changes/${changeId}/run`, body, abortSignal)) {
          onEvent(event);
          if (event.type !== "text") continue;
          text += event.delta;
          yield { content: textContent(text) };
        }
      } catch (error) {
        failure = error;
        throw error;
      } finally {
        onEvent({ type: "ended", error: failure });
      }
    },
  };
}
