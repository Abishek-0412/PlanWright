import { domMax, LazyMotion, MotionConfig } from "motion/react";
import { useState, type ReactNode } from "react";
import { Board } from "./Board";
import { CodeLinks } from "./CodeLinks";
import { Composer } from "./Composer";
import { PlanButton } from "./PlanButton";
import { Privacy } from "./Privacy";
import { ScreenDeck } from "./ScreenDeck";
import { Stage } from "./Stage";
import { Start } from "./Start";
import { TopBar } from "./TopBar";
import { Why } from "./Why";
import "./landing.css";

/**
 * The public home page. Its cast is the 21 pages of an example project: they open the site, act out what Planwright
 * does with them, and fold into the prompt sheet that everything after is written on. The app starts at #/projects.
 */
export function Landing() {
  return (
    <LazyMotion features={domMax} strict>
      <MotionConfig reducedMotion="user">
        <div id="top" className="lp text-base leading-relaxed">
          <a
            href="#why"
            className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-40 focus:rounded-lg focus:bg-raised focus:px-4 focus:py-2"
          >
            Skip the story
          </a>
          <TopBar />
          <main>
            <Stage />
            <Section id="why" title="An agent builds what you tell it" intro="Whatever you leave out, it guesses. The answers are often in your documents already, or only you can give them.">
              <Why />
            </Section>
            <Section title="Written down isn’t the same as built" intro="Names in your documents are looked up in your code folder, which is only read. If one is missing, you choose: plan a smaller version, or build that part first.">
              <CodeLinks />
            </Section>
            <Screens />
            <Section id="when" title="When it helps" intro="For developers and small teams who keep specs, and build with a coding agent. Not for typos, and not for projects with nothing written down.">
              <Composer />
            </Section>
            <Section title="What’s in the finished plan" intro="One Markdown file to copy or download.">
              <Contents />
            </Section>
            <Section id="privacy" title="What leaves your computer" intro="Run everything locally, or use a hosted model for fuller plans. Switch to see what moves.">
              <Privacy />
            </Section>
            <Section id="start" title="Your first plan" intro="Not ready to use your own project? Open the finished sample in the app and look around.">
              <Start />
            </Section>
            <Section id="faq" title="Questions">
              <Faq />
            </Section>
            <Closing />
          </main>
        </div>
      </MotionConfig>
    </LazyMotion>
  );
}

const HEADING = "text-[clamp(2.25rem,5vw,4.75rem)] leading-[0.98] font-medium tracking-[-0.038em] text-balance";

function Section({ id, title, intro, children }: { id?: string; title: string; intro?: string; children: ReactNode }) {
  return (
    <section id={id} className="mx-auto max-w-[90rem] px-6 py-16 lg:px-10 lg:py-28">
      <h2 className={`max-w-[18ch] ${HEADING}`}>{title}</h2>
      {intro && <p className="mt-5 max-w-[38rem] text-lg text-pretty text-quiet">{intro}</p>}
      <div className="mt-10 lg:mt-16">{children}</div>
    </section>
  );
}

function Screens() {
  return (
    <section className="px-3 py-10 lg:px-6">
      <div className="lp-shade mx-auto grid max-w-[87rem] items-center gap-14 overflow-clip rounded-3xl bg-doc-interface px-6 py-16 text-on-doc lg:grid-cols-2 lg:px-16 lg:py-24">
        <div>
          <h2 className={HEADING}>The states people forget</h2>
          <p className="mt-5 max-w-[30rem] text-lg text-pretty">
            The plan says what each screen shows when it works and when it fails. You see it before any code is written.
          </p>
        </div>
        <ScreenDeck />
      </div>
    </section>
  );
}

const CONTENTS = [
  ["Scope", "What’s included, what isn’t, and what must stay as it is"],
  ["Decisions", "Your answers, and any assumption made without one"],
  ["Tasks", "In order, with the files to touch and a “done when” check for each"],
  ["Screens", "Layout, behaviour, and every state, with a preview you can look at"],
  ["Conflicts and risks", "Where documents disagree, and what could go wrong"],
  ["Sources", "The section behind each task, so you can check it yourself"],
];

/** Set like the contents page of a book. */
function Contents() {
  return (
    <dl>
      {CONTENTS.map(([term, text]) => (
        <div
          key={term}
          className="group items-baseline gap-4 py-4 transition-[padding] md:flex lg:py-5"
        >
          <dt className="text-[clamp(1.5rem,2.6vw,2.25rem)] leading-tight font-medium tracking-[-0.02em] transition-[translate] duration-300 group-hover:translate-x-3">
            {term}
          </dt>
          <span className="lp-leader hidden md:block" aria-hidden />
          <dd className="text-pretty text-quiet md:w-[29rem] md:text-lg">{text}</dd>
        </div>
      ))}
    </dl>
  );
}

const FAQ = [
  ["Does it change my code?", "No. Planwright reads your documents and code and writes a prompt. Your coding agent makes the changes, in your repository, where you can review them."],
  ["Which agents can use the prompt?", "Any coding agent that accepts text, such as Claude Code, Codex or Cursor. The prompt has ordered tasks, checks to run, and instructions to stop when the code disagrees with the plan."],
  ["What if my documents are out of date?", "Conflicts between sections are listed before planning. With a code folder connected, parts that are described but not built are pointed out too."],
  ["Can I trust the plan without reading it?", "No, read it first. Models can miss things, which is why every task links to its sources and sections that weren’t checked are marked."],
  ["Do I need an account?", "No. It runs on your computer and only accepts connections from it. A hosted model needs your own OpenRouter key."],
  ["Where is everything stored?", "In one database file inside the Planwright folder. Deleting a project removes its documents and plans, and never touches your original files."],
];

function Faq() {
  return (
    <div className="lp-faq grid gap-3 lg:ml-[33%]">
      {FAQ.map(([question, answer]) => (
        <details key={question} className="rounded-2xl bg-rail">
          <summary className="flex min-h-16 items-center gap-3 rounded-2xl px-6 py-3 text-lg font-medium transition-colors hover:bg-hover">
            {question}
          </summary>
          <p className="max-w-[44rem] pr-6 pb-6 pl-14 text-quiet">{answer}</p>
        </details>
      ))}
    </div>
  );
}

/** The pages return to the hand they were dealt in, ready for the next change. */
function Closing() {
  const [picked, setPicked] = useState(-1);
  return (
    <section className="lp-field relative mt-10 overflow-clip bg-field text-on-field">
      <div className="flex flex-col items-center px-6 pt-24 text-center lg:pt-32">
        <h2 className="max-w-[14ch] text-[clamp(2.75rem,8vw,7.5rem)] leading-[0.95] font-medium tracking-[-0.045em] text-balance">
          What are you changing next?
        </h2>
        <div className="mt-9">
          <PlanButton />
        </div>
      </div>
      <div className="relative h-80 lg:h-[26rem]" aria-hidden>
        <Board scene={0} picked={picked} onPick={setPicked} chosen={1} onChoose={() => {}} />
      </div>
      <footer className="relative flex flex-wrap items-center justify-between gap-x-8 gap-y-3 bg-field px-6 py-6 text-sm lg:px-10">
        <span>Planwright</span>
        <span>Runs on your computer. No account.</span>
      </footer>
    </section>
  );
}
