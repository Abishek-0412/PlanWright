"""Compares a change with the project's code. The model names things; plain code looks for them."""

import re

from planwright.domain import (
    BuildPlan,
    ChangeState,
    CodeCheck,
    CodePart,
    GapQuestion,
    PathFixes,
    ReliedOnParts,
    Section,
)
from planwright.ingestion.codebase import Codebase
from planwright.llm.ports import LanguageModel
from planwright.services import prompts

MISSING_PARTS_QUESTION_ID = "code"
SMALLER_VERSION = "Plan a smaller version that fits today's code"
BUILD_FIRST = "Build the missing parts first"
_MAX_PARTS = 8
_MAX_TERMS = 4
_MAX_EVIDENCE = 4
_MIN_MISSING_NAMES = 2
_MAX_NAMES_SHOWN = 8
_MAX_PARTS_IN_QUESTION = 6
_CODE_NAME = re.compile(r"\b(?:[a-z][a-z0-9]*(?:_[a-z0-9]+)+|[a-z]+(?:[A-Z][a-z0-9]+)+)\b")
_CODE_SPAN = re.compile(r"`([^`\n]+)`")
_WORD = re.compile(r"[A-Za-z]\w{3,}")
# A path inside a sentence: folders and a file name with an extension, but not part of a web address.
_PATH_IN_TEXT = re.compile(r"(?<![\w/:.@-])(?:[\w@.\[\]()$-]+/)+[\w@.\[\]$-]+\.[a-zA-Z]\w{0,9}(?![\w/])")


async def check_code(
    codebase: Codebase, state: ChangeState, affected: list[Section], model: LanguageModel
) -> CodeCheck:
    parts = [part for section in affected if (part := _unbuilt_section(codebase, section))]
    reply = await model.fill(
        "planner", ReliedOnParts, prompts.RELIED_ON, prompts.relied_on_prompt(state), state.usage
    )
    documents = "\n".join(source.text for source in state.sources).lower()
    for part in reply.parts[:_MAX_PARTS]:
        # Names the documents never mention are the model's own ideas, often for the new feature.
        terms = [term for term in part.search_terms if term.strip() and term.lower() in documents][
            :_MAX_TERMS
        ]
        already_missing = {name for unbuilt in parts for name in unbuilt.search_terms if not unbuilt.files}
        if not terms or already_missing.issuperset(terms):
            continue
        matches = [found for term in terms if (found := codebase.find(term, _MAX_EVIDENCE))]
        # One shared word, such as "users", is not proof that a part exists.
        is_found = len(matches) * 2 >= len(terms)
        files = dict.fromkeys(path for found in matches for path in found) if is_found else {}
        parts.append(CodePart(name=part.name, search_terms=terms, files=list(files)[:_MAX_EVIDENCE]))
    return CodeCheck(file_count=len(codebase.files), parts=parts)


def _unbuilt_section(codebase: Codebase, section: Section) -> CodePart | None:
    """A section counts as not built when the code lacks two thirds of the names it uses."""
    names = set(_CODE_NAME.findall(section.text))
    for span in _CODE_SPAN.findall(section.text):
        names.update(_WORD.findall(span))
    missing = sorted(name for name in names if not codebase.uses_name(name))
    if len(missing) < _MIN_MISSING_NAMES or len(missing) * 3 < len(names) * 2:
        return None
    return CodePart(
        name=" > ".join(section.heading.split(" > ")[-2:]),
        search_terms=missing[:_MAX_NAMES_SHOWN],
        files=[],
        section_id=section.id,
    )


def missing_parts_question(check: CodeCheck) -> GapQuestion | None:
    missing = [part.name for part in check.parts if not part.files]
    if not missing:
        return None
    listed = ", ".join(missing[:_MAX_PARTS_IN_QUESTION])
    if len(missing) > _MAX_PARTS_IN_QUESTION:
        listed += f" and {len(missing) - _MAX_PARTS_IN_QUESTION} more"
    return GapQuestion(
        id=MISSING_PARTS_QUESTION_ID,
        question=f"The documents describe these, but they were not found in the code: {listed}. "
        "What should the plan do?",
        why="Tasks that build on something that does not exist cannot be carried out.",
        options=[SMALLER_VERSION, BUILD_FIRST, "They exist under other names"],
        recommended=SMALLER_VERSION,
    )


async def correct_paths(
    plan: BuildPlan, codebase: Codebase, code_map: str, state: ChangeState, model: LanguageModel
) -> list[str]:
    """Make every path in the plan real or marked as new. Returns the ones that could not be settled."""
    for task in plan.tasks:
        for file in task.files:
            file.path = file.path.strip().removeprefix("./")
    wrong = _wrong_paths(plan, codebase)
    fixes = {path: match for path in wrong if (match := codebase.closest(path))}
    unsettled = [path for path in wrong if path not in fixes]
    if unsettled:
        reply = await model.fill(
            "planner",
            PathFixes,
            prompts.FIX_PATHS,
            prompts.fix_paths_prompt(plan, unsettled, code_map),
            state.usage,
        )
        for fix in reply.fixes:
            if fix.wrong in unsettled and fix.right in codebase.paths:
                fixes[fix.wrong] = fix.right
    for task in plan.tasks:
        task.details = [_replace_paths(line, fixes) for line in task.details]
        task.done_when = [_replace_paths(line, fixes) for line in task.done_when]
        for file in task.files:
            file.path = fixes.get(file.path, file.path)
            file.is_new = file.path not in codebase.paths and file.is_new
        task.files = list({file.path: file for file in task.files}.values())
    plan.assumptions = [_replace_paths(line, fixes) for line in plan.assumptions]
    remaining = _wrong_paths(plan, codebase)
    for task in plan.tasks:
        task.files = [file for file in task.files if file.path not in remaining]
    return remaining


def _wrong_paths(plan: BuildPlan, codebase: Codebase) -> list[str]:
    new = {file.path for task in plan.tasks for file in task.files if file.is_new}
    named = [file.path for task in plan.tasks for file in task.files]
    texts = [line for task in plan.tasks for line in [*task.details, *task.done_when]] + plan.assumptions
    named += [path for text in texts for path in _PATH_IN_TEXT.findall(text)]
    return [path for path in dict.fromkeys(named) if path not in codebase.paths and path not in new]


def _replace_paths(text: str, fixes: dict[str, str]) -> str:
    return _PATH_IN_TEXT.sub(lambda match: fixes.get(match.group(0), match.group(0)), text)
