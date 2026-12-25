import { animate, useReducedMotion } from "motion/react";
import * as m from "motion/react-m";
import { useEffect, useRef, useState } from "react";
import { TRAVEL } from "./motion";

const CASES = [
  {
    situation: "A new feature",
    request: "Let customers pause their subscription for up to three months.",
    help: "Finds the rules the feature has to respect, and lists what must not change.",
    looksFor: [
      ["What happens to the next invoice", "Is a paused month free, or billed at a lower price?"],
      ["Emails that assume an active plan", "Which emails should stop during a pause?"],
      ["Who is allowed to pause", "Only the owner, or any admin?"],
    ],
  },
  {
    situation: "A rule written in many places",
    request: "Raise the upload limit from 25 MB to 100 MB.",
    help: "Checks every section for the old number, and shows where the documents already disagree.",
    looksFor: [
      ["Every section that states the limit", "Two sections disagree. Which number is right?"],
      ["Error messages that quote it", "Should the message name the new limit?"],
      ["Plans that sell more storage", "Does every plan get 100 MB?"],
    ],
  },
  {
    situation: "A project you don’t know",
    request: "Add a weekly summary email for managers.",
    help: "Links every task to the section it came from, so you read the parts that matter first.",
    looksFor: [
      ["How email is sent today", "Use the same service, or a new one?"],
      ["What makes someone a manager", "Is it a role, or anyone who leads a project?"],
      ["Whether people can turn it off", "Is it on or off to begin with?"],
    ],
  },
  {
    situation: "Work you hand over",
    request: "Let people sign in with a link sent by email.",
    help: "Puts decisions, screens, tasks and checks in one file, so nobody needs the conversation behind it.",
    looksFor: [
      ["How long a link works", "Fifteen minutes, or a day?"],
      ["What an expired link shows", "Offer a new link on the same screen?"],
      ["Accounts that already use a password", "Keep passwords working, or replace them?"],
    ],
  },
];
const PAPERS = ["bg-doc-product -rotate-3", "bg-doc-billing rotate-1", "bg-doc-api rotate-4"];

/** Pick a situation: the request writes itself, and the questions it raises are dealt onto the table. */
export function Composer() {
  const [selected, setSelected] = useState(0);
  const { request, help, looksFor } = CASES[selected];
  return (
    <div>
      <div role="radiogroup" aria-label="Situation" className="flex flex-wrap gap-2">
        {CASES.map(({ situation }, index) => (
          <label
            key={situation}
            className="flex min-h-11 cursor-pointer items-center rounded-full border border-control px-5 font-medium transition-colors hover:bg-hover has-checked:border-accent has-checked:bg-accent has-checked:text-on-accent has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent"
          >
            <input
              type="radio"
              name="situation"
              className="sr-only"
              checked={index === selected}
              onChange={() => setSelected(index)}
            />
            {situation}
          </label>
        ))}
      </div>
      <Typed key={request} text={request} />
      <div className="mt-10 grid gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,2.2fr)]">
        <p className="max-w-[22rem] text-lg text-quiet">{help}</p>
        <ul aria-label="What it would look for, and ask you" className="grid gap-4 sm:grid-cols-3 lg:gap-0">
          {looksFor.map(([item, question], index) => (
            <m.li
              key={item}
              initial={{ y: 120, opacity: 0, rotate: 12 }}
              whileInView={{ y: 0, opacity: 1, rotate: 0 }}
              viewport={{ once: true, amount: 0.2 }}
              transition={{ ...TRAVEL, delay: 0.15 + index * 0.1 }}
              className="lg:not-first:-ml-3"
            >
              <div
                className={`lp-paper flex h-full flex-col justify-between gap-6 rounded-xl p-5 text-on-doc transition-[rotate,translate] duration-300 hover:-translate-y-2 hover:rotate-0 lg:min-h-60 lg:p-7 ${PAPERS[index]}`}
              >
                <p className="text-xl leading-tight font-medium lg:text-2xl">{item}</p>
                <p className="border-t border-on-doc/25 pt-3">
                  <span className="block text-sm">It may ask you</span>
                  {question}
                </p>
              </div>
            </m.li>
          ))}
        </ul>
      </div>
    </div>
  );
}

/** Writes the sentence out once it is on screen. Its full length is laid out from the start, so nothing jumps. */
function Typed({ text }: { text: string }) {
  const ref = useRef<HTMLParagraphElement>(null);
  const isReduced = useReducedMotion();
  const [shown, setShown] = useState(isReduced ? text.length : 0);
  useEffect(() => {
    if (isReduced) return;
    let typing: ReturnType<typeof animate> | undefined;
    const observer = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return;
      observer.disconnect();
      typing = animate(0, text.length, {
        duration: text.length * 0.018,
        ease: "linear",
        onUpdate: (value) => setShown(Math.round(value)),
      });
    });
    observer.observe(ref.current!);
    return () => {
      observer.disconnect();
      typing?.stop();
    };
  }, [text, isReduced]);
  return (
    <p
      ref={ref}
      className="mt-8 border-b-2 border-ink pb-6 text-[clamp(1.875rem,4.6vw,4.25rem)] leading-[1.06] font-medium tracking-[-0.03em]"
    >
      <span className="sr-only whitespace-normal">{text}</span>
      <span aria-hidden>
        {text.slice(0, shown)}
        <span className={`-mr-1 inline-block h-[0.8em] w-1 translate-y-[0.08em] bg-highlight ${shown === text.length ? "opacity-0" : ""}`} />
        <span className="opacity-0">{text.slice(shown)}</span>
      </span>
    </p>
  );
}
