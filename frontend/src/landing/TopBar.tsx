import { Menu, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { PROJECTS_HREF } from "../app/route";

const LINKS = [
  ["how", "How it works"],
  ["why", "Why"],
  ["when", "When it helps"],
  ["privacy", "Privacy"],
  ["start", "Get started"],
  ["faq", "Questions"],
] as const;

/** Which linked section is on screen, and whether the dark stage is still behind the bar. */
function useWhereabouts() {
  const [current, setCurrent] = useState<string>("how");
  const [isOnStage, setIsOnStage] = useState(true);
  useEffect(() => {
    const find = () => {
      const line = window.innerHeight * 0.35;
      const passed = LINKS.filter(([id]) => document.getElementById(id)!.getBoundingClientRect().top <= line);
      setCurrent(passed.at(-1)?.[0] ?? "how");
      // The prompt sheet has covered the screen a little before the stage ends.
      setIsOnStage(document.getElementById("how")!.getBoundingClientRect().bottom > window.innerHeight * 1.28);
    };
    find();
    window.addEventListener("scroll", find, { passive: true });
    window.addEventListener("resize", find);
    return () => {
      window.removeEventListener("scroll", find);
      window.removeEventListener("resize", find);
    };
  }, []);
  return { current, isOnStage };
}

export function TopBar() {
  const { current, isOnStage } = useWhereabouts();
  const menu = useRef<HTMLDialogElement>(null);
  const closeMenu = () => menu.current!.close();

  return (
    <>
      <header
        className={`fixed inset-x-0 top-0 z-30 transition-colors duration-300 ${isOnStage ? "text-on-field" : "bg-page text-ink"}`}
      >
        <div className="mx-auto flex min-h-16 max-w-[90rem] items-center gap-6 px-6 lg:px-10">
          <a href="#top" className="flex items-center gap-2.5 rounded-md text-lg font-medium focus-visible:outline-current">
            <img src="/icon.svg" alt="" className="size-6" />
            Planwright
          </a>
          <nav aria-label="Page" className="ml-auto hidden gap-1 text-[0.9375rem] whitespace-nowrap lg:flex">
            {LINKS.map(([id, label]) => (
              <a
                key={id}
                href={`#${id}`}
                aria-current={current === id && !isOnStage ? "true" : undefined}
                className="rounded-full px-3.5 py-2 transition-colors hover:bg-current/10 focus-visible:outline-current aria-[current]:bg-tint"
              >
                {label}
              </a>
            ))}
          </nav>
          <a
            href={PROJECTS_HREF}
            className="ml-auto inline-flex min-h-10 items-center rounded-full border border-current/50 px-5 text-[0.9375rem] font-medium whitespace-nowrap transition-[background-color,scale] hover:bg-current/10 focus-visible:outline-current active:scale-[0.97] lg:ml-0"
          >
            Open app
          </a>
          <button
            type="button"
            aria-label="Menu"
            aria-haspopup="dialog"
            onClick={() => menu.current!.showModal()}
            className="-mr-2 grid size-11 place-items-center rounded-full hover:bg-current/10 focus-visible:outline-current lg:hidden"
          >
            <Menu className="size-5" aria-hidden />
          </button>
        </div>
      </header>

      <dialog
        ref={menu}
        aria-label="Menu"
        className="lp-menu lp-field m-0 h-dvh max-h-none w-screen max-w-none bg-field px-6 text-on-field"
      >
        <div className="flex min-h-16 items-center justify-between text-lg font-medium">
          Planwright
          <button
            type="button"
            aria-label="Close menu"
            onClick={closeMenu}
            className="-mr-2 grid size-11 place-items-center rounded-lg focus-visible:outline-on-field"
          >
            <X className="size-5" aria-hidden />
          </button>
        </div>
        <ul className="mt-6">
          {LINKS.map(([id, label]) => (
            <li key={id} className="border-b border-field-line">
              <a
                href={`#${id}`}
                onClick={closeMenu}
                className="block py-4 text-3xl font-medium tracking-[-0.02em] focus-visible:outline-on-field"
              >
                {label}
              </a>
            </li>
          ))}
        </ul>
      </dialog>
    </>
  );
}
