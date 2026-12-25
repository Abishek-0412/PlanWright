import * as m from "motion/react-m";
import { useId } from "react";
import { SLIDE } from "./motion";

/** One choice from a few, with the selection sliding to it. Built to Astryx's SegmentedControl specification. */
export function Segmented<Option extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: readonly Option[];
  value: Option;
  onChange: (option: Option) => void;
}) {
  const id = useId();
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex max-w-full rounded-lg border border-line p-1">
      {options.map((option) => (
        <label
          key={option}
          className="relative flex min-h-10 cursor-pointer items-center rounded-md px-3 text-center text-sm font-medium text-quiet transition-colors hover:text-ink has-checked:text-on-accent has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent sm:px-4"
        >
          <input
            type="radio"
            name={id}
            className="sr-only"
            checked={value === option}
            onChange={() => onChange(option)}
          />
          {value === option && (
            <m.span layoutId={id} transition={SLIDE} className="absolute inset-0 rounded-md bg-accent" aria-hidden />
          )}
          <span className="relative">{option}</span>
        </label>
      ))}
    </div>
  );
}
