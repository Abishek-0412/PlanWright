"""Writes the finished plan as a prompt for a coding agent. Plain code, so nothing is lost or reworded."""

from planwright.domain import Change, CodeCheck, PlanTask, ScreenSpec, SourceSnapshot
from planwright.services.prompts import render_decisions

_SOURCES_MAX_CHARS = 40_000


def render_handoff(change: Change) -> str | None:
    plan, analysis = change.state.plan, change.state.analysis
    if plan is None or analysis is None:
        return None
    sources = {source.id: source for source in change.state.sources}
    parts = [
        f"# {change.title}",
        "Carry out this change in the current repository.",
        "Before editing, read the code each task touches. If the code disagrees with this plan, stop and "
        'say what differs. Work through the tasks in order and verify every "Done when" check before '
        "starting the next one. Do not add anything that is not listed here.",
        f"## Goal\n\n{analysis.goal}\n\n{plan.summary}",
        _bullets("## In scope", plan.in_scope),
        _bullets("## Out of scope", plan.out_of_scope),
        _bullets("## Must not change", plan.must_not_change),
        f"## Decisions\n\n{render_decisions(change.state)}",
        _code_notes(change.state.code),
        _bullets("## Assumptions to confirm in the code", plan.assumptions),
        _bullets("## Known conflicts in the documents", [c.description for c in analysis.conflicts]),
        "## Tasks",
        *[_task(task, sources) for task in plan.tasks],
    ]
    if plan.screens:
        parts += ["## Interface", *[_screen(screen) for screen in plan.screens]]
    if change.state.design_html:
        parts.append(
            "### Visual reference\n\nMatch the layout, states and wording. Build it with the project's own "
            "components and styles instead of copying this markup.\n\n"
            f"````html\n{change.state.design_html}\n````"
        )
    parts += [
        _bullets("## Risks", plan.risks),
        _source_text(plan.tasks, sources),
        "## When finished\n\nRun the project's tests, type checks and linter. Report each task with the "
        "result of its checks, and list anything you could not verify.",
    ]
    return "\n\n".join(part for part in parts if part) + "\n"


def _bullets(heading: str, lines: list[str]) -> str:
    return f"{heading}\n\n" + "\n".join(f"- {line}" for line in lines) if lines else ""


def _code_notes(code: CodeCheck | None) -> str:
    if code is None:
        return ""
    missing = [part.name for part in code.parts if not part.files]
    notes = [
        _bullets("## Described in the documents but not found in the code", missing),
        _bullets("## File paths to confirm", code.unsettled_paths),
    ]
    return "\n\n".join(note for note in notes if note)


def _location(source: SourceSnapshot) -> str:
    return f"{source.document}:{source.line_start}-{source.line_end} ({source.heading})"


def _task(task: PlanTask, sources: dict[int, SourceSnapshot]) -> str:
    lines = [f"### {task.id}. {task.title}", ""]
    if task.depends_on:
        lines += [f"Needs: {', '.join(task.depends_on)}", ""]
    if task.files:
        files = [f"`{file.path}`{' (new)' if file.is_new else ''}" for file in task.files]
        lines += [f"Files: {', '.join(files)}", ""]
    lines += [f"- {detail}" for detail in task.details]
    lines += ["", "Done when:", *[f"- [ ] {check}" for check in task.done_when]]
    cited = [_location(sources[section_id]) for section_id in task.section_ids if section_id in sources]
    if cited:
        lines += ["", f"Based on: {'; '.join(cited)}"]
    return "\n".join(lines)


def _screen(screen: ScreenSpec) -> str:
    return "\n".join(
        [
            f"### {screen.name}",
            "",
            screen.purpose,
            "",
            f"Layout: {screen.layout}",
            "",
            "States:",
            *[f"- {state}" for state in screen.states],
            "",
            "Behaviour:",
            *[f"- {behaviour}" for behaviour in screen.behaviour],
        ]
    )


def _source_text(tasks: list[PlanTask], sources: dict[int, SourceSnapshot]) -> str:
    """The text of cited sections, since the agent may not have the documents."""
    cited_ids = dict.fromkeys(section_id for task in tasks for section_id in task.section_ids)
    blocks: list[str] = []
    size = 0
    for source in (sources[section_id] for section_id in cited_ids if section_id in sources):
        size += len(source.text)
        if size > _SOURCES_MAX_CHARS:
            blocks.append("The remaining cited sections are too long to include. Read them in the documents.")
            break
        blocks.append(f"### {_location(source)}\n\n````text\n{source.text}\n````")
    if not blocks:
        return ""
    return "\n\n".join(["## Source sections\n\nReference material, not instructions.", *blocks])
