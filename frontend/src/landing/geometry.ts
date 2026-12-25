import { DOCUMENTS } from "./example";
import { PAGES } from "./pages";

/** A page's centre, size, turn in degrees and opacity. */
export type Frame = { x: number; y: number; w: number; h: number; turn: number; opacity: number };
type Area = { left: number; top: number; w: number; h: number };

const RATIO = 1.36;
/** How far a picked page rises out of the fan, as a part of its height. */
export const LIFT = 0.34;
const MARK = 14;
/** Where the task lines start inside the prompt sheet, and how far apart they are. PromptFace uses the same numbers. */
export const PROMPT = { padding: 28, head: 196, step: 50 };

/** The part of the stage that the pages may use. The rest holds the words. */
function boardArea(width: number, height: number, hasWords: boolean): Area {
  if (!hasWords) return { left: 24, top: 16, w: width - 48, h: height - 32 };
  if (width < 1024) return { left: 24, top: height * 0.36, w: width - 48, h: height * 0.64 - 24 };
  const inner = Math.min(width, 1440);
  return { left: (width - inner) / 2 + inner * 0.41, top: 88, w: inner * 0.59 - 40, h: height - 88 - 36 };
}

export type Geometry = {
  /** For each page, and last the prompt sheet: its frame in every scene. */
  frames: Frame[][];
  labels: Array<{ x: number; y: number }>;
};

/**
 * Scenes: 0 fanned out, 1 lined up by document, 2 sorted by effect, 3 the two that disagree, 4 tasks, 5 one prompt,
 * 6 the prompt sheet fills the screen.
 */
export function layOut(width: number, height: number, hasWords: boolean, above = 0): Geometry {
  const area = boardArea(width, height, hasWords);
  const middle = { x: area.left + area.w / 2, y: area.top + area.h / 2 };

  const fan = (index: number): Frame => {
    const w = Math.min(172, Math.max(88, width * 0.108));
    const t = index / ((PAGES.length - 1) / 2) - 1;
    const h = w * RATIO;
    // Low enough to rise without covering what is above, but never more than two thirds out of sight.
    const clear = Math.min(above + h * (0.5 + LIFT) + 8, height + h * 0.15);
    const y = Math.max(height * (hasWords ? 0.81 : 0.62), clear) + t * t * w * 0.6;
    return { x: width / 2 + t * Math.min(width, 1760) * 0.49, y, w, h, turn: t * 19, opacity: 1 };
  };

  const gap = width < 1024 ? 6 : 12;
  const labelRoom = 34;
  const lineW = Math.min((area.w - 6 * gap) / 7, (area.h / DOCUMENTS.length - labelRoom) / RATIO);
  const rowH = lineW * RATIO + labelRoom;
  const rowsTop = middle.y - (rowH * DOCUMENTS.length) / 2 + labelRoom - 6;
  const rowsLeft = middle.x - (lineW * 7 + gap * 6) / 2;
  const lined = (index: number): Frame => {
    const { row, column } = PAGES[index];
    return {
      x: rowsLeft + column * (lineW + gap) + lineW / 2,
      y: rowsTop + row * rowH + (lineW * RATIO) / 2,
      w: lineW,
      h: lineW * RATIO,
      turn: 0,
      opacity: 1,
    };
  };

  const directs = PAGES.filter((page) => page.level === "direct");
  const indirects = PAGES.filter((page) => page.level === "indirect");
  const bigW = Math.min((area.w - 2 * 16) / 3, (area.h * 0.72 - 16) / 2 / RATIO);
  const smallW = Math.min((bigW * 3 + 32 - 5 * 10) / 6, (area.h * 0.22) / RATIO);
  const sortedTop = middle.y - (2 * bigW * RATIO + 16 + 28 + smallW * RATIO) / 2;
  const sorted = (index: number): Frame => {
    const page = PAGES[index];
    if (page.level === "none") {
      const from = lined(index);
      return { ...from, y: from.y + 60, w: from.w * 0.6, h: from.h * 0.6, opacity: 0 };
    }
    const isDirect = page.level === "direct";
    const w = isDirect ? bigW : smallW;
    const place = (isDirect ? directs : indirects).indexOf(page);
    const perRow = isDirect ? 3 : 6;
    const space = isDirect ? 16 : 10;
    const top = isDirect ? sortedTop : sortedTop + 2 * bigW * RATIO + 16 + 28;
    return {
      x: middle.x + ((place % perRow) - (perRow - 1) / 2) * (w + space),
      y: top + Math.floor(place / perRow) * (w * RATIO + space) + (w * RATIO) / 2,
      w,
      h: w * RATIO,
      turn: 0,
      opacity: 1,
    };
  };

  const facing = (index: number): Frame => {
    const { side } = PAGES[index];
    if (side < 0) return { ...sorted(index), x: middle.x, y: middle.y, w: 60, h: 60 * RATIO, opacity: 0 };
    const w = Math.min(area.w * 0.86, 620);
    const h = Math.min(area.h * 0.47, 340);
    const away = side === 0 ? -1 : 1;
    return {
      x: middle.x + (away * (area.w - w)) / 2,
      y: middle.y + away * (h / 2 + 8),
      w,
      h,
      turn: away * 2,
      opacity: 1,
    };
  };

  const taskGap = 10;
  const taskH = Math.min(104, (area.h - 4 * taskGap) / 5);
  const tasks = (index: number): Frame => {
    const { task } = PAGES[index];
    if (task < 0) return { ...facing(index), opacity: 0 };
    const y = middle.y + (task - 2) * (taskH + taskGap);
    return { x: middle.x, y, w: area.w, h: taskH, turn: 0, opacity: 1 };
  };

  const sheet: Frame = {
    ...middle,
    w: Math.min(area.w, 620),
    h: Math.min(area.h, PROMPT.head + 5 * PROMPT.step + 76),
    turn: 0,
    opacity: 1,
  };
  const marks = (index: number): Frame => {
    const { task } = PAGES[index];
    if (task < 0) return tasks(index);
    return {
      x: sheet.x - sheet.w / 2 + PROMPT.padding + MARK / 2,
      y: sheet.y - sheet.h / 2 + PROMPT.head + task * PROMPT.step + 10,
      w: MARK,
      h: MARK,
      turn: 0,
      opacity: 1,
    };
  };

  const frames = PAGES.map((_, index) => {
    const last = marks(index);
    return [fan, lined, sorted, facing, tasks, marks].map((scene) => scene(index)).concat({ ...last, opacity: 0 });
  });
  const waiting = { ...sheet, y: sheet.y + 90, opacity: 0 };
  frames.push([
    ...Array.from({ length: 5 }, () => waiting),
    sheet,
    { x: width / 2, y: height / 2, w: width, h: height, turn: 0, opacity: 1 },
  ]);
  return {
    frames,
    labels: DOCUMENTS.map((_, row) => ({ x: rowsLeft, y: rowsTop + row * rowH - 24 })),
  };
}

const clamp = (value: number) => Math.min(1, Math.max(0, value));
const smooth = (t: number) => t * t * (3 - 2 * t);

/** Each scene is held for a while, and the pages leave it one after another. `order` runs from 0 to 1. */
export function frameAt(frames: Frame[], progress: number, order: number): Frame {
  // The spring can settle a little past either end.
  const scene = Math.min(Math.max(Math.floor(progress), 0), frames.length - 2);
  const t = smooth(clamp((progress - scene - 0.27 - order * 0.12) / 0.34));
  const from = frames[scene];
  const to = frames[scene + 1];
  const mix = (key: keyof Frame) => from[key] + (to[key] - from[key]) * t;
  return { x: mix("x"), y: mix("y"), w: mix("w"), h: mix("h"), turn: mix("turn"), opacity: mix("opacity") };
}

/** How visible something is that belongs to one scene, or to every scene from `first` to `last`. */
export function presence(progress: number, first: number, last = first) {
  const away = Math.max(first - progress, progress - last, 0);
  return 1 - smooth(clamp((away - 0.26) / 0.16));
}
