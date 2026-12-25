import { motion } from "motion/react";
import { useState } from "react";
import type { Change } from "../api/client";
import { Button } from "../ui/controls";

type Question = NonNullable<Change["state"]["analysis"]>["questions"][number];

export function Questions({
  questions,
  onSubmit,
}: {
  questions: Question[];
  onSubmit: (answers: Record<string, string>) => void;
}) {
  const [answers, setAnswers] = useState<Record<string, string>>(() =>
    Object.fromEntries(questions.map((question) => [question.id, question.recommended])),
  );
  const answer = (id: string, value: string) => setAnswers((current) => ({ ...current, [id]: value }));

  return (
    <motion.form
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, ease: [0.16, 1, 0.3, 1] }}
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit(answers);
      }}
      className="rounded-xl border border-line bg-raised"
    >
      {questions.map((question) => {
        const isCustom = !question.options.includes(answers[question.id] ?? "");
        return (
          <fieldset key={question.id} className="border-b border-line px-5 py-4">
            <legend className="float-left mb-1 w-full font-semibold">{question.question}</legend>
            <p className="clear-both mb-3 text-sm text-quiet">{question.why}</p>
            <div className="space-y-1">
              {question.options.map((option) => (
                <label key={option} className="flex min-h-8 items-center gap-2.5 rounded-md px-1 hover:bg-hover">
                  <input
                    type="radio"
                    name={question.id}
                    className="size-4"
                    checked={answers[question.id] === option}
                    onChange={() => answer(question.id, option)}
                  />
                  <span>{option}</span>
                  {option === question.recommended && <span className="text-sm text-quiet">Suggested</span>}
                </label>
              ))}
              <div className="flex min-h-8 items-center gap-2.5 px-1">
                <input
                  type="radio"
                  name={question.id}
                  className="size-4"
                  aria-label="Another answer"
                  checked={isCustom}
                  onChange={() => answer(question.id, "")}
                />
                <input
                  type="text"
                  maxLength={2000}
                  aria-label={`Your own answer: ${question.question}`}
                  placeholder="Another answer"
                  value={isCustom ? answers[question.id] : ""}
                  onChange={(event) => answer(question.id, event.target.value)}
                  className="h-8 min-w-0 flex-1 border-b border-line bg-transparent outline-none placeholder:text-quiet focus:border-accent"
                />
              </div>
            </div>
          </fieldset>
        );
      })}
      <div className="px-5 py-4">
        <Button type="submit" variant="primary">
          Write the plan
        </Button>
      </div>
    </motion.form>
  );
}
