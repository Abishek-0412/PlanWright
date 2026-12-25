import { AnimatePresence } from "motion/react";
import * as m from "motion/react-m";
import { useState } from "react";
import { documentFill } from "./pages";
import { SLIDE } from "./motion";
import { Segmented } from "./Segmented";

const WAYS = ["The request alone", "With a plan"] as const;
type Way = (typeof WAYS)[number];

/** What the example's one-sentence request leaves open, and where the plan gets each answer. */
const OPEN = [
  { question: "What can a guest do?", answer: "View and comment, in shared projects only", source: "product.md" },
  { question: "Can a guest find other projects by searching?", answer: "No, and a check proves it", source: "product.md" },
  { question: "Does a guest use a paid seat?", answer: "No, the seat count leaves guests out", source: "billing.md" },
  { question: "What if someone is invited twice?", answer: "Only one email is sent", source: "api.md" },
  { question: "What if the invitation can’t be sent?", answer: "The dialog says so and offers to try again", source: "interface.md" },
];

/** The problem Planwright solves, shown on the page's own example. */
export function Why() {
  const [way, setWay] = useState<Way>("The request alone");
  const isPlanned = way === "With a plan";
  return (
    <>
      <div className="mb-6">
        <Segmented label="What the agent is given" options={WAYS} value={way} onChange={setWay} />
      </div>
      <dl>
        {OPEN.map(({ question, answer, source }, index) => (
          <div
            key={question}
            className="grid items-center gap-x-10 gap-y-2 border-t border-line py-4 md:min-h-20 md:grid-cols-2"
          >
            <dt className="text-lg font-medium lg:text-2xl lg:tracking-[-0.01em]">{question}</dt>
            <dd className="flex min-h-10 items-center">
              <AnimatePresence mode="wait" initial={false}>
                <m.span
                  key={way}
                  initial={{ opacity: 0, x: 40, rotate: 3 }}
                  animate={{ opacity: 1, x: 0, rotate: 0, transition: { ...SLIDE, delay: index * 0.06 } }}
                  exit={{ opacity: 0, transition: { duration: 0.08 } }}
                  className={isPlanned ? `lp-paper rounded-lg px-4 py-2 font-medium text-on-doc ${documentFill(source)}` : "text-quiet"}
                >
                  {isPlanned ? answer : "Not in the request, so the agent has to guess"}
                </m.span>
              </AnimatePresence>
            </dd>
          </div>
        ))}
      </dl>
    </>
  );
}
