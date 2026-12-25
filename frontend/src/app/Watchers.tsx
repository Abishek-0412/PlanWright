import { useEffect, useRef } from "react";
import "./watchers.css";

const PAGES = [
  ["Product", "var(--color-doc-product)"],
  ["Billing", "var(--color-doc-billing)"],
  ["API", "var(--color-doc-api)"],
  ["Interface", "var(--color-doc-interface)"],
] as const;

export type Mood = "watching" | "refusing" | "leaving";

/**
 * The example's documents from the home page, looking over the top of the sign-in form. Each character typed shuts
 * one more pair of eyes. When the password is shown, one page cannot resist and peeks.
 */
export function Watchers({ typed, isShown, mood }: { typed: number; isShown: boolean; mood: Mood }) {
  const group = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const look = (event: PointerEvent) => {
      for (const page of group.current!.children as HTMLCollectionOf<HTMLElement>) {
        const box = page.getBoundingClientRect();
        const x = event.clientX - (box.left + box.width / 2);
        const y = event.clientY - (box.top + 40);
        const reach = Math.min(1, Math.hypot(x, y) / 160) / (Math.hypot(x, y) || 1);
        page.style.setProperty("--look-x", (x * reach).toFixed(2));
        page.style.setProperty("--look-y", (y * reach).toFixed(2));
      }
    };
    window.addEventListener("pointermove", look, { passive: true });
    return () => window.removeEventListener("pointermove", look);
  }, []);

  return (
    <div ref={group} aria-hidden className="watchers" data-mood={mood}>
      {PAGES.map(([name, color], index) => {
        const isShut = typed > index;
        const isPeeking = isShut && isShown && name === "API";
        return (
          <div key={name} className="watcher" style={{ "--page": color, "--index": index } as React.CSSProperties}>
            <div className="watcher-face">
              <Eye isShut={isShut} />
              <Eye isShut={isShut && !isPeeking} isPeeking={isPeeking} />
            </div>
            <span className="mt-2.5 block text-center text-[0.8125rem] font-medium">{name}</span>
          </div>
        );
      })}
    </div>
  );
}

function Eye({ isShut, isPeeking = false }: { isShut: boolean; isPeeking?: boolean }) {
  return (
    <span className="watcher-eye" data-shut={isShut} data-peeking={isPeeking}>
      <span className="watcher-ball">
        <span className="watcher-pupil" />
        <span className="watcher-lid" />
      </span>
      <svg viewBox="0 0 28 28" className="watcher-lash">
        <path d="M4 14 Q14 23 24 14" />
      </svg>
    </span>
  );
}
