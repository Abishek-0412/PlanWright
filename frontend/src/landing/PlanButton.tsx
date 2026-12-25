import { ArrowRight } from "lucide-react";
import { PROJECTS_HREF } from "../app/route";

/** The page's one main action. */
export function PlanButton() {
  return (
    <a
      href={PROJECTS_HREF}
      className="group inline-flex min-h-13 items-center gap-2.5 rounded-full bg-highlight px-7 font-medium whitespace-nowrap text-on-doc transition-[background-color,scale] hover:bg-doc-billing focus-visible:outline-on-field active:scale-[0.97]"
    >
      Plan a change
      <ArrowRight className="size-4.5 transition-[translate] group-hover:translate-x-1" aria-hidden />
    </a>
  );
}
