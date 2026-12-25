import { Check, Copy } from "lucide-react";
import { useMotionValueEvent, type MotionValue } from "motion/react";
import * as m from "motion/react-m";
import { useCallback, useId, useLayoutEffect, useRef, useState, type RefObject } from "react";
import { CONFLICT, DOCUMENTS, QUESTION, TASKS } from "./example";
import { frameAt, layOut, LIFT, presence, PROMPT, type Geometry } from "./geometry";
import { TRAVEL } from "./motion";
import { affects, documentFill, PAGES, type Page } from "./pages";

export type Choice = { chosen: number; onChoose: (side: number) => void };
type BoardProps = Choice & {
  /** The scene to show: a moving value while the stage is scrolled, or a number for a still picture. */
  scene: MotionValue<number> | number;
  hasWords?: boolean;
  /** What stands above the fan. A lifted page stays clear of it. */
  above?: RefObject<HTMLElement | null>;
  picked?: number;
  onPick?: (page: number) => void;
};

/** The 21 pages and the prompt sheet. They are placed by hand on every frame, so React renders them only once. */
export function Board({ scene, hasWords = false, above, picked = -1, onPick, chosen, onChoose }: BoardProps) {
  const board = useRef<HTMLDivElement>(null);
  const geometry = useRef<Geometry>(null);
  const group = useId();
  /** A still picture only needs the faces of its own scene. */
  const needs = (first: number) => typeof scene !== "number" || scene === first;

  const place = useCallback((progress: number) => {
    if (!geometry.current) return;
    const { frames, labels } = geometry.current;
    const { clientWidth } = board.current!;
    board.current!.querySelectorAll<HTMLElement>("[data-sheet]").forEach((sheet, index) => {
      const { x, y, w, h, turn, opacity } = frameAt(frames[index], progress, index / frames.length);
      sheet.style.transform = `translate(${x - w / 2}px, ${y - h / 2}px) rotate(${turn}deg)`;
      sheet.style.width = `${w}px`;
      sheet.style.height = `${h}px`;
      sheet.style.opacity = `${opacity}`;
      sheet.style.borderRadius = w >= clientWidth ? "0" : `${Math.min(14, w * 0.09 + 2)}px`;
      // Tasks travel on top of the prompt sheet; in the fan every page keeps its turn.
      sheet.style.zIndex = progress > 2.5 && PAGES[index]?.task >= 0 ? "3" : "";
      sheet.style.visibility = opacity === 0 ? "hidden" : "visible";
    });
    board.current!.querySelectorAll<HTMLElement>("[data-face]").forEach((face) => {
      const [first, last] = face.dataset.face!.split("-").map(Number);
      const visible = presence(progress, first, last);
      face.style.opacity = `${visible}`;
      face.style.visibility = visible === 0 ? "hidden" : "visible";
    });
    // Lines of text are "read" one page after another while the pages stand in line.
    board.current!.querySelectorAll<HTMLElement>("[data-lines]").forEach((lines, index) => {
      const read = Math.min(1, Math.max(0, (progress - 0.72 - (index / PAGES.length) * 0.4) / 0.06));
      lines.style.opacity = `${0.28 + read * 0.62}`;
    });
    board.current!.querySelectorAll<HTMLElement>("[data-label]").forEach((label, row) => {
      label.style.transform = `translate(${labels[row].x}px, ${labels[row].y}px)`;
    });
    board.current!.querySelector<HTMLElement>("[data-fill]")!.style.opacity = `${Math.min(1, Math.max(0, (progress - 5.3) / 0.35))}`;
  }, []);

  useLayoutEffect(() => {
    const element = board.current!;
    const measure = () => {
      geometry.current = layOut(element.clientWidth, element.clientHeight, hasWords, above?.current?.offsetHeight);
      place(typeof scene === "number" ? scene : scene.get());
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => observer.disconnect();
  }, [scene, hasWords, above, place]);

  return (
    <div ref={board} className="absolute inset-0 overflow-clip" onPointerLeave={() => onPick?.(-1)}>
      {typeof scene !== "number" && <Follow scene={scene} onChange={place} />}
      {DOCUMENTS.map(({ name }) => (
        <span key={name} data-label data-face="1" className="absolute top-0 left-0 text-sm whitespace-nowrap">
          {name}
        </span>
      ))}
      {PAGES.map((page, index) => (
        <div
          key={index}
          data-sheet
          className={"lp-sheet"}
          onPointerEnter={() => onPick?.(index)}
        >
          <m.div
            initial={{ y: "150%" }}
            animate={{ y: liftOf(index, picked) }}
            transition={{ ...TRAVEL, delay: picked < 0 ? 0.012 * index : 0.02 * Math.abs(index - picked) }}
            className={`lp-paper size-full ${documentFill(page.document)} ${index === picked ? "lp-picked" : ""}`}
          >
            <PageFace page={page} />
            {page.effect && needs(2) && (
              <p data-face="2" className="lp-effect absolute inset-x-0 bottom-0 p-[10cqw] text-sm leading-snug">
                {page.effect}
              </p>
            )}
            {page.side >= 0 && needs(3) && <QuoteFace side={page.side} group={group} chosen={chosen} onChoose={onChoose} />}
            {page.task >= 0 && needs(4) && <TaskFace task={page.task} chosen={chosen} />}
          </m.div>
        </div>
      ))}
      <div data-sheet className="lp-sheet z-2 overflow-clip bg-on-field text-on-doc">
        <div data-fill className="absolute inset-0 bg-page" />
        {needs(5) && <PromptFace chosen={chosen} />}
      </div>
    </div>
  );
}

function Follow({ scene, onChange }: { scene: MotionValue<number>; onChange: (progress: number) => void }) {
  useMotionValueEvent(scene, "change", onChange);
  return null;
}

function liftOf(index: number, picked: number) {
  if (picked < 0) return "0%";
  if (index === picked) return `${-LIFT * 100}%`;
  return affects(PAGES[picked], PAGES[index]) ? "-17%" : "0%";
}

function PageFace({ page }: { page: Page }) {
  return (
    <div data-face="0-2" className="absolute inset-0 p-[10cqw]">
      <p className="lp-page-title">{page.title}</p>
      <div data-lines className="mt-[8cqw] space-y-[6cqw]">
        {[100, 84, 94, 58].map((width) => (
          <div key={width} className="h-px bg-current" style={{ width: `${width}%` }} />
        ))}
      </div>
    </div>
  );
}

function QuoteFace({ side, group, chosen, onChoose }: Choice & { side: number; group: string }) {
  const { section, source, quote, task, check } = CONFLICT[side];
  const isChosen = chosen === side;
  return (
    <label
      data-face="3"
      className="absolute inset-0 flex cursor-pointer flex-col justify-between p-5 has-focus-visible:outline-3 has-focus-visible:-outline-offset-6 has-focus-visible:outline-on-doc lg:p-8"
    >
      <input
        type="radio"
        name={group}
        className="sr-only"
        checked={isChosen}
        onChange={() => onChoose(side)}
      />
      <span className="text-[clamp(1.375rem,2.6vw,2.375rem)] leading-[1.12] font-medium tracking-[-0.02em] text-balance">
        “{quote}”
      </span>
      <span className="border-t border-on-doc/25 pt-3 max-sm:text-sm">
        <span className="block font-medium">If this is right: {task.toLowerCase()}</span>
        <span className="max-sm:hidden">{check}</span>
      </span>
      <span className="flex items-end justify-between gap-4 text-[0.9375rem]">
        <span>
          {section}, in {source}
        </span>
        <span
          className={`flex min-h-10 shrink-0 items-center gap-2 rounded-full border border-on-doc px-4 font-medium transition-colors ${isChosen ? "bg-on-doc text-on-field" : ""}`}
        >
          {isChosen && <Check className="size-4" aria-hidden />}
          {isChosen ? "This is right" : "Choose this"}
        </span>
      </span>
    </label>
  );
}

/** The task a finding turned into. The seat task follows the answer to the conflict. */
function taskAt(task: number, chosen: number) {
  const { title, file, isNew, check, isSeatTask } = TASKS[task];
  const answer = CONFLICT[chosen];
  return { file, isNew, title: isSeatTask ? answer.task : title, check: isSeatTask ? answer.check : check };
}

function TaskFace({ task, chosen }: { task: number; chosen: number }) {
  const { title, file, check } = taskAt(task, chosen);
  return (
    <div data-face="4" className="absolute inset-0 flex items-center gap-4 px-4 lg:gap-6 lg:px-7">
      <span className="text-2xl font-medium tabular-nums lg:text-3xl">{task + 1}</span>
      <div className="min-w-0">
        <p className="leading-tight font-medium lg:text-xl">{title}</p>
        <p className="mt-1 text-sm leading-snug max-lg:hidden">Done when: {check}</p>
        <p className="mt-0.5 truncate font-mono text-xs">{file}</p>
      </div>
    </div>
  );
}

const GOAL = `Guests can ${QUESTION.options[QUESTION.suggested].rule} the projects shared with them, and nothing else.`;

function PromptFace({ chosen }: { chosen: number }) {
  const [isCopied, setIsCopied] = useState(false);
  const tasks = TASKS.map((_, index) => taskAt(index, chosen));
  const settled = `“${CONFLICT[chosen].quote}”`;
  const copy = async () => {
    const lines = tasks.map(
      ({ title, file, isNew, check }) => `- [ ] ${title}\n      File: ${file}${isNew ? " (new)" : ""}\n      Done when: ${check}`,
    );
    await navigator.clipboard.writeText(
      `# Add guest access\n\nCarry out this change in the current repository.\n\n## Goal\n${GOAL}\n\n## Settled\n${settled}\n\n## Tasks\n${lines.join("\n")}\n`,
    );
    setIsCopied(true);
    setTimeout(() => setIsCopied(false), 1800);
  };
  return (
    <div data-face="5" className="absolute inset-0 font-mono text-xs leading-[1.6] sm:text-[0.8125rem]" style={{ padding: PROMPT.padding }}>
      <div className="flex items-center justify-between gap-4 font-sans">
        <p className="text-xl font-medium tracking-[-0.015em]">Add guest access</p>
        <button
          type="button"
          onClick={() => void copy()}
          className="inline-flex min-h-11 items-center gap-2 rounded-full bg-on-doc px-5 text-sm font-medium text-on-field transition-[scale] focus-visible:outline-on-doc active:scale-[0.97]"
        >
          {isCopied ? <Check className="size-4" aria-hidden /> : <Copy className="size-4" aria-hidden />}
          <span aria-live="polite">{isCopied ? "Copied" : "Copy"}</span>
        </button>
      </div>
      <p className="mt-3">{GOAL}</p>
      <p className="mt-2">Settled: {settled}</p>
      <ul className="absolute inset-x-0" style={{ top: PROMPT.head, paddingInline: PROMPT.padding }}>
        {tasks.map(({ title, file }) => (
          <li key={file} className="truncate pl-7" style={{ height: PROMPT.step }}>
            <span className="font-sans text-[0.9375rem] leading-5 font-medium">{title}</span>
            <br />
            {file}
          </li>
        ))}
      </ul>
    </div>
  );
}
