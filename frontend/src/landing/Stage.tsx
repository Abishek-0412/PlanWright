import { useMotionValueEvent, useScroll, useSpring, useTransform } from "motion/react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Board, type Choice } from "./Board";
import { REQUEST } from "./example";
import { presence } from "./geometry";
import { affects, PAGES } from "./pages";
import { PlanButton } from "./PlanButton";
import { useMediaQuery } from "./useMediaQuery";

const SCENES: Array<{ step: string; title: string; text: ReactNode }> = [
  {
    step: "Read",
    title: "Every page gets read",
    text: <>All 21, not only the ones that sound related. They’re checked against one sentence: “{REQUEST}”</>,
  },
  {
    step: "Sort",
    title: "Twelve are touched",
    text: "Six have to change. Six more, the small ones, could be affected. The other nine step back, and you can check why.",
  },
  {
    step: "Settle",
    title: "Two of them disagree",
    text: "An agent would pick one without telling you. Planwright stops and asks. Which one is right?",
  },
  {
    step: "Plan",
    title: "Findings become tasks",
    text: "In order, each with the file to touch and a check that proves it’s done. Your answer is already in there.",
  },
  {
    step: "Prompt",
    title: "One prompt comes out",
    text: "Paste it into the coding agent you already use, inside your repository.",
  },
];

/** The scenes after the opening, and the last move, in which the prompt sheet becomes the page. */
const MOVES = SCENES.length + 1;
const SEATS = PAGES.findIndex((page) => page.side === 0);

/** The opening and the story. The same pages play every part as the reader scrolls. */
export function Stage() {
  const [chosen, setChosen] = useState(1);
  const choice = { chosen, onChoose: setChosen };
  const canPin = useMediaQuery(
    "(prefers-reduced-motion: no-preference) and ((min-height: 44rem) or ((min-width: 64rem) and (min-height: 38rem)))",
  );
  return canPin ? <PinnedStage {...choice} /> : <StillStage {...choice} />;
}

function PinnedStage(choice: Choice) {
  const track = useRef<HTMLElement>(null);
  const words = useRef<HTMLDivElement>(null);
  const opening = useRef<HTMLDivElement>(null);
  const [current, setCurrent] = useState(0);
  const [picked, pick] = usePick(current === 0);
  const { scrollYProgress } = useScroll({ target: track, offset: ["start start", "end end"] });
  const scene = useSpring(
    useTransform(scrollYProgress, (value) => value * MOVES),
    { stiffness: 170, damping: 32, mass: 0.5 },
  );

  useMotionValueEvent(scene, "change", (progress) => {
    setCurrent(Math.round(progress));
    [...words.current!.children].forEach((child, index) => {
      const block = child as HTMLElement;
      const visible = presence(progress, index);
      block.style.opacity = `${visible}`;
      block.style.transform = `translateY(${(index - progress) * 60}px)`;
      block.style.visibility = visible === 0 ? "hidden" : "visible";
      block.style.pointerEvents = visible > 0.5 ? "auto" : "none";
    });
  });

  const goTo = (index: number) => {
    const { top, height } = track.current!.getBoundingClientRect();
    window.scrollTo({ top: window.scrollY + top + ((height - window.innerHeight) / MOVES) * index });
  };

  return (
    <section
      ref={track}
      id="how"
      className="relative bg-field text-on-field"
      style={{ height: `${MOVES * 95 + 100}svh` }}
    >
      <div className="lp-field sticky top-0 h-svh overflow-clip bg-field">
        <Board scene={scene} hasWords above={opening} picked={picked} onPick={current === 0 ? pick : undefined} {...choice} />
        <div ref={words} className="pointer-events-none absolute inset-0">
          <div ref={opening} className="absolute inset-x-0 top-0 px-6 pt-[clamp(5.5rem,13svh,8.5rem)]">
            <Opening picked={picked} />
          </div>
          {SCENES.map(({ title, text }) => (
            <div
              key={title}
              style={{ opacity: 0, visibility: "hidden" }}
              className="absolute inset-x-0 top-0 mx-auto max-w-[90rem] px-6 pt-22 lg:flex lg:h-full lg:items-center lg:px-10 lg:pt-0"
            >
              <div className="lg:w-[33%]">
                <SceneWords title={title}>{text}</SceneWords>
              </div>
            </div>
          ))}
        </div>
        <ol
          className={`absolute inset-x-0 bottom-8 mx-auto hidden max-w-[90rem] gap-1 px-7 transition-opacity duration-300 lg:flex ${current >= 1 && current <= SCENES.length ? "" : "pointer-events-none opacity-0 has-focus-visible:opacity-100"}`}
        >
          {SCENES.map(({ step }, index) => (
            <li key={step}>
              <button
                type="button"
                aria-current={current === index + 1 ? "step" : undefined}
                onClick={() => goTo(index + 1)}
                className="min-h-11 rounded-full px-3.5 text-sm font-medium text-on-field transition-colors hover:bg-field-soft focus-visible:outline-on-field aria-[current]:bg-on-field aria-[current]:text-on-doc"
              >
                {step}
              </button>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}

/** The same story as a series of still pictures, for less motion and for low screens. */
function StillStage(choice: Choice) {
  const [picked, pick] = usePick(false);
  return (
    <section id="how" className="lp-field bg-field px-6 pt-28 pb-16 text-on-field lg:px-10">
      <Opening picked={picked} />
      <div className="relative -mx-6 h-72 lg:-mx-10">
        <Board scene={0} picked={picked} onPick={pick} {...choice} />
      </div>
      {SCENES.map(({ title, text }, index) => (
        <div key={title} className="mx-auto mt-20 max-w-3xl">
          <SceneWords title={title}>{text}</SceneWords>
          <div className="relative -mx-6 mt-8 h-[34rem]">
            <Board scene={index + 1} {...choice} />
          </div>
        </div>
      ))}
    </section>
  );
}

/** Which page is lifted. Left alone, the opening shows one example by itself. */
function usePick(showsExample: boolean) {
  const [picked, setPicked] = useState(-1);
  const isTouched = useRef(false);
  useEffect(() => {
    if (!showsExample || isTouched.current) return;
    const set = (page: number) => () => {
      if (!isTouched.current) setPicked(page);
    };
    const timers = [setTimeout(set(SEATS), 1700), setTimeout(set(-1), 5200)];
    return () => {
      timers.forEach(clearTimeout);
      if (!isTouched.current) setPicked(-1);
    };
  }, [showsExample]);
  const pick = (page: number) => {
    isTouched.current = true;
    setPicked(page);
  };
  return [picked, pick] as const;
}

function Opening({ picked }: { picked: number }) {
  const page = PAGES[picked];
  const reached = page ? PAGES.filter((other) => affects(page, other)).length : 0;
  return (
    <div className="mx-auto flex max-w-[64rem] flex-col items-center text-center">
      <h1 className="text-[clamp(2.625rem,min(6.6vw,11.5svh),6.25rem)] leading-[0.98] font-medium tracking-[-0.04em] text-balance">
        Change one thing, see everything it touches
      </h1>
      <p className="mt-5 max-w-[36rem] text-lg text-pretty">
        Planwright reads all your project’s documents and your code, then writes the plan for your coding agent.
      </p>
      <div className="mt-7">
        <PlanButton />
      </div>
      <p className="mt-6 min-h-12 text-[0.9375rem]" aria-hidden>
        {page ? (
          <>
            Change <strong>{page.title}</strong> in {page.document},{" "}
            {reached === 0 ? "and nothing else moves" : `and ${reached} other pages may change`}
          </>
        ) : (
          "Point at a page"
        )}
      </p>
    </div>
  );
}

function SceneWords({ title, children }: { title: string; children: ReactNode }) {
  return (
    <>
      <h2 className="text-[clamp(2.125rem,4.3vw,4rem)] leading-none font-medium tracking-[-0.035em] text-balance">{title}</h2>
      <p className="mt-4 max-w-[30rem] text-pretty lg:mt-6 lg:text-lg">{children}</p>
    </>
  );
}
