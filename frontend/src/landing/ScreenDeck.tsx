import { CircleAlert, CircleCheck } from "lucide-react";
import * as m from "motion/react-m";
import { useState } from "react";
import { TRAVEL } from "./motion";
import { Segmented } from "./Segmented";

const STATES = ["Ready", "Invited", "Could not send"] as const;
type State = (typeof STATES)[number];

const MESSAGE: Record<State, { text: string; tone: string; Icon?: typeof CircleCheck }> = {
  Ready: { text: "Guests don’t use a paid seat.", tone: "text-quiet" },
  Invited: { text: "Invitation sent to sam@example.com", tone: "font-medium", Icon: CircleCheck },
  "Could not send": {
    text: "The invitation wasn’t sent. Check the address and try again.",
    tone: "font-medium text-danger",
    Icon: CircleAlert,
  },
};

/** Where a card lies, by how many cards are above it. */
const DEPTH = [
  { x: "0%", y: 0, rotate: 0, scale: 1 },
  { x: "5%", y: -16, rotate: 4, scale: 0.96 },
  { x: "-5%", y: -22, rotate: -4, scale: 0.93 },
];

/** The example's dialog in all its states, as a deck. Choosing a state brings its card to the top. */
export function ScreenDeck() {
  const [state, setState] = useState<State>("Ready");
  return (
    <div className="flex flex-col items-center gap-14">
      <div className="grid w-full max-w-md" aria-live="polite">
        {STATES.map((name, index) => {
          const depth = (index - STATES.indexOf(state) + STATES.length) % STATES.length;
          return (
            <m.div
              key={name}
              aria-hidden={depth !== 0}
              initial={false}
              animate={DEPTH[depth]}
              transition={TRAVEL}
              style={{ zIndex: STATES.length - depth }}
              className="lp-paper col-start-1 row-start-1 rounded-2xl bg-raised p-6 text-ink"
            >
              {/* Only the top card shows its text, or the edges of the others would show cut letters. */}
              <div className={`transition-opacity duration-300 ${depth === 0 ? "" : "opacity-0"}`}>
                <Dialog state={name} />
              </div>
            </m.div>
          );
        })}
      </div>
      <div className="rounded-xl bg-page text-ink">
        <Segmented label="State of the dialog" options={STATES} value={state} onChange={setState} />
      </div>
    </div>
  );
}

/** A picture of a dialog, so its own controls are not real. */
function Dialog({ state }: { state: State }) {
  const { text, tone, Icon } = MESSAGE[state];
  return (
    <>
      <p className="text-lg font-medium">Share “Website relaunch”</p>
      <p className="mt-5 text-sm font-medium">Email</p>
      <p className="mt-1.5 rounded-md border border-line px-3 py-2">
        {state === "Invited" ? <span className="text-quiet">name@company.com</span> : "sam@example.com"}
      </p>
      <p className="mt-4 text-sm font-medium">Invite as</p>
      <p className="mt-1.5 rounded-md border border-line px-3 py-2">
        Guest <span className="text-quiet">sees this project only</span>
      </p>
      <p className={`mt-4 flex min-h-12 gap-2 text-[0.9375rem] ${tone}`}>
        {Icon && <Icon className="mt-0.5 size-4.5 shrink-0" aria-hidden />}
        {text}
      </p>
      <p className="mt-2 rounded-md bg-accent py-2.5 text-center font-medium text-on-accent">
        {state === "Could not send" ? "Try again" : "Send invitation"}
      </p>
    </>
  );
}
