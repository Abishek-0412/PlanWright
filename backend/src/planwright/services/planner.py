"""Takes a change from request to finished plan. Each stage is saved, so a stopped run continues."""

import asyncio
import logging
import re
from collections.abc import AsyncIterator

from planwright.core.errors import ConflictError, ModelError
from planwright.domain import (
    BuildPlan,
    Change,
    ChangeAnalysis,
    ChangeMessage,
    ChangeState,
    CodeCheck,
    Coverage,
    GapList,
    ImpactReport,
    ScanBatch,
    Section,
    SectionImpact,
    SourceSnapshot,
    Verdict,
)
from planwright.ingestion.codebase import Codebase
from planwright.llm.ports import LanguageModel, SectionJudge
from planwright.repositories.changes import ChangeRepository
from planwright.repositories.documents import DocumentRepository
from planwright.repositories.projects import ProjectRepository
from planwright.retrieval.search import SectionSearch
from planwright.services import prompts
from planwright.services.batching import run_batches, split_batches
from planwright.services.code_check import check_code, correct_paths, missing_parts_question
from planwright.services.events import ChangedEvent, JobEvent, ProgressEvent, TextEvent

logger = logging.getLogger(__name__)

_SEARCH_LIMIT = 6
_SECOND_OPINION_LIMIT = 10
_MAX_QUESTIONS = 5
_OVERVIEW_MAX_CHARS = 6_000
_HTML_DOCUMENT = re.compile(r"(?:<!doctype html[^>]*>\s*)?<html.*?</html>", re.IGNORECASE | re.DOTALL)


class PlannerService:
    def __init__(
        self,
        projects: ProjectRepository,
        changes: ChangeRepository,
        documents: DocumentRepository,
        search: SectionSearch,
        model: LanguageModel,
        batch_max_chars: int,
        analysis_max_chars: int,
        code_max_chars: int,
        judge: SectionJudge | None = None,
    ):
        self._judge = judge
        self._projects = projects
        self._changes = changes
        self._documents = documents
        self._search = search
        self._model = model
        self._batch_max_chars = batch_max_chars
        self._analysis_max_chars = analysis_max_chars
        self._code_max_chars = code_max_chars

    async def run(
        self, change_id: int, message: str | None, answers: dict[str, str] | None
    ) -> AsyncIterator[JobEvent]:
        change = self._changes.get(change_id)
        revision = self._take_input(change, message, answers)

        reply = ""
        async for event in self._advance(change, revision):
            if isinstance(event, TextEvent):
                reply += event.delta
            yield event
        if reply:
            self._changes.add_message(change.id, ChangeMessage(role="assistant", content=reply))

    def _take_input(self, change: Change, message: str | None, answers: dict[str, str] | None) -> str | None:
        """Record what the user sent. Returns the text when it asks to revise a finished plan."""
        state = change.state
        revision = None
        if answers is not None:
            if state.status != "needs_answers" or state.analysis is None:
                raise ConflictError("This change has no open questions.")
            state.answers = {
                question.id: answers.get(question.id, "").strip() or question.recommended
                for question in state.analysis.questions
            }
            message = "\n".join(
                f"{question.question}\n**{state.answers[question.id]}**\n"
                for question in state.analysis.questions
            )
        elif message is None:
            if not state.request:
                raise ConflictError("Describe the change first.")
        elif state.plan:
            revision = message
        elif state.analysis:
            # Typed instead of using the form: take the text as the decision, defaults for the rest.
            state.answers = state.answers or {q.id: q.recommended for q in state.analysis.questions}
            state.revisions.append(message)
        else:
            state.request, state.coverage, state.sources = message, None, []

        if message:
            self._save_user_message(change.id, message)
        self._changes.save(change)
        return revision

    def _save_user_message(self, change_id: int, message: str) -> None:
        entry = ChangeMessage(role="user", content=message)
        history = self._changes.messages(change_id)
        if not history or history[-1] != entry:  # A retry sends the same message again.
            self._changes.add_message(change_id, entry)

    async def _advance(self, change: Change, revision: str | None) -> AsyncIterator[JobEvent]:
        state = change.state
        if state.coverage is None:
            async for event in self._scan(change):
                yield event
            yield ChangedEvent()
            yield TextEvent(delta=_describe_coverage(state))

        codebase = await self._read_code(change.project_id)
        if codebase and state.code is None and state.analysis is None:
            yield ProgressEvent(stage="code")
            affected_ids = {impact.section_id for impact in state.coverage.affected}
            sections = self._documents.sections(change.project_id)
            affected = [section for section in sections if section.id in affected_ids]
            state.code = await check_code(codebase, state, affected, self._model)
            self._changes.save(change)
            yield ChangedEvent()
            yield TextEvent(delta=_describe_code(state.code))

        if state.analysis is None:
            yield ProgressEvent(stage="analyse")
            state.analysis = await self._analyse(change.project_id, state)
            change.title = state.analysis.title.strip()[:80] or change.title
            if not state.analysis.questions:
                state.answers = {}
            self._changes.save(change)
            yield ChangedEvent()

        if state.status == "needs_answers":
            count = len(state.analysis.questions)
            subject = "One decision is" if count == 1 else f"{count} decisions are"
            yield TextEvent(
                delta=f"\n\n{subject} missing from the documents and would change the plan. "
                "Answer below, or accept the suggestions."
            )
            return

        if state.plan is None or revision:
            yield ProgressEvent(stage="plan")
            plan = await self._plan(change.project_id, state, state.analysis, revision, codebase)
            if revision:
                state.revisions.append(revision)
            state.plan, state.design_html = plan, None
            self._changes.save(change)
            yield ChangedEvent()
            yield TextEvent(delta=_describe_plan(plan, is_revision=revision is not None))

        if state.plan.screens and state.design_html is None:
            yield ProgressEvent(stage="design")
            state.design_html = await self._design(state, state.plan)
            self._changes.save(change)
            yield ChangedEvent()
            if state.design_html:
                yield TextEvent(delta="\n\nThe interface preview is ready in Design.")
            else:
                yield TextEvent(
                    delta="\n\nThe model did not return a usable preview. The written screen "
                    "descriptions are still in the plan."
                )

    async def _scan(self, change: Change) -> AsyncIterator[ProgressEvent]:
        state = change.state
        sections = self._documents.sections(change.project_id)
        if not sections:
            raise ConflictError("Add at least one document to the project first.")

        async def check(batch: list[Section]) -> dict[int, Verdict]:
            if self._judge:
                try:
                    return await self._judge.judge(state.request, batch)
                except ModelError:
                    logger.info("No decision model available, using the reader model")
            prompt = prompts.scan_prompt(state.request, batch)
            if len(batch) == 1:
                # Without a list or an id to fill in, small models answer reliably.
                return {
                    batch[0].id: await self._model.fill(
                        "reader", Verdict, prompts.SCAN_ONE, prompt, state.usage
                    )
                }
            reply = await self._model.fill("reader", ScanBatch, prompts.SCAN_MANY, prompt, state.usage)
            batch_ids = {section.id for section in batch}
            return {v.section_id: v for v in reply.verdicts if v.section_id in batch_ids}

        affected: dict[int, SectionImpact] = {}
        waiting = {section.id: section for section in sections}
        last_error: ModelError | None = None
        yield ProgressEvent(stage="scan", total=len(sections))
        # Models sometimes skip a section, so whatever is left gets a second try on its own.
        for max_chars in (self._batch_max_chars, 1):
            batches = split_batches(list(waiting.values()), max_chars)
            async for _, verdicts in run_batches(batches, check):
                if isinstance(verdicts, ModelError):
                    last_error = verdicts
                    continue
                found = {
                    section_id: SectionImpact(
                        section_id=section_id, level=verdict.level, reason=verdict.reason
                    )
                    for section_id, verdict in verdicts.items()
                    if verdict.level != "none"
                }
                affected |= found
                for section_id in verdicts:
                    del waiting[section_id]
                yield ProgressEvent(
                    stage="scan",
                    done=len(sections) - len(waiting),
                    total=len(sections),
                    checked_ids=list(verdicts),
                    affected_ids=list(found),
                )
            if len(waiting) == len(sections):
                break  # Nothing worked, so the model is unavailable and trying again would only wait.
        if last_error and len(waiting) == len(sections):
            raise last_error

        # Search is a second opinion: it adds close matches and decides what the planner reads first.
        # A document replaced during the scan has new sections, which this run has not checked.
        scanned = {section.id for section in sections}
        by_relevance = [
            section.id
            for section in await self._search.search(change.project_id, state.request, len(sections))
            if section.id in scanned
        ]
        for section_id in by_relevance[:_SECOND_OPINION_LIMIT]:
            affected.setdefault(
                section_id,
                SectionImpact(
                    section_id=section_id,
                    level="indirect",
                    reason="Added by search: it closely matches the request. The model saw no direct effect.",
                ),
            )
        rank = {section_id: position for position, section_id in enumerate(by_relevance)}
        ranked = sorted(
            affected.values(),
            key=lambda impact: (impact.level != "direct", rank.get(impact.section_id, len(rank))),
        )
        self._keep_sources(state, sections, ranked, list(waiting))
        self._changes.save(change)

    def _keep_sources(
        self,
        state: ChangeState,
        sections: list[Section],
        ranked: list[SectionImpact],
        unchecked: list[int],
    ) -> None:
        by_id = {section.id: section for section in sections}
        unread: list[int] = []
        size = 0
        kept: set[int] = set()
        for impact in ranked:
            size += len(by_id[impact.section_id].text)
            (kept.add if size <= self._analysis_max_chars else unread.append)(impact.section_id)
        state.section_ids = [section.id for section in sections]
        state.sources = [_snapshot(section) for section in sections if section.id in kept]
        state.coverage = Coverage(
            total=len(sections), unchecked_ids=unchecked, affected=ranked, unread_ids=unread
        )

    async def _analyse(self, project_id: int, state: ChangeState) -> ChangeAnalysis:
        report = await self._model.fill(
            "planner",
            ImpactReport,
            prompts.ANALYSE,
            prompts.analyse_prompt(state, self._overview(project_id)),
            state.usage,
        )
        gaps = await self._model.fill(
            "planner", GapList, prompts.ASK, prompts.ask_prompt(state, report), state.usage
        )
        code_question = missing_parts_question(state.code) if state.code else None
        questions = ([code_question] if code_question else []) + gaps.questions
        analysis = ChangeAnalysis(**report.model_dump(), questions=questions[:_MAX_QUESTIONS])
        known_ids = {source.id for source in state.sources}
        for cited in [*analysis.impacts, *analysis.conflicts]:
            cited.section_ids = _known(cited.section_ids, known_ids)
        analysis.conflicts = [conflict for conflict in analysis.conflicts if conflict.section_ids]
        for number, question in enumerate(analysis.questions, 1):
            question.id = f"q{number}"
            if question.recommended not in question.options:
                question.options.insert(0, question.recommended)
        return analysis

    async def _read_code(self, project_id: int) -> Codebase | None:
        """Read again on every run, so a plan matches the code as it is now."""
        code_path = self._projects.get(project_id).code_path
        return await asyncio.to_thread(Codebase.read, code_path) if code_path else None

    def _overview(self, project_id: int) -> str:
        lines = [
            f"- {section.document}, {section.heading}: {section.note.summary}"
            for section in self._documents.sections(project_id)
            if section.note
        ]
        if not lines:
            return ""
        return f"<project_overview>\n{'\n'.join(lines)[:_OVERVIEW_MAX_CHARS]}\n</project_overview>\n\n"

    async def _plan(
        self,
        project_id: int,
        state: ChangeState,
        analysis: ChangeAnalysis,
        revision: str | None,
        codebase: Codebase | None,
    ) -> BuildPlan:
        if revision:
            known = {source.id for source in state.sources}
            found = await self._search.search(project_id, revision, _SEARCH_LIMIT)
            state.sources += [_snapshot(section) for section in found if section.id not in known]
        code_map = ""
        if codebase and state.code:
            about = f"{state.request} {analysis.model_dump_json(include={'impacts', 'goal'})}"
            code_map = codebase.describe(about, self._code_max_chars)
        plan = await self._model.fill(
            "planner",
            BuildPlan,
            prompts.PLAN,
            prompts.plan_prompt(state, analysis, revision, code_map),
            state.usage,
        )
        if not plan.tasks:
            raise ModelError("The model returned a plan without tasks. Run it again.")
        if codebase and state.code:
            state.code.unsettled_paths = await correct_paths(plan, codebase, code_map, state, self._model)
        else:
            for task in plan.tasks:
                task.files = []
        return _with_valid_references(plan, {source.id for source in state.sources})

    async def _design(self, state: ChangeState, plan: BuildPlan) -> str:
        cited_ids = {section_id for task in plan.tasks for section_id in task.section_ids}
        sources = [source for source in state.sources if source.id in cited_ids]
        reply = await self._model.write(
            "planner", prompts.DESIGN, prompts.design_prompt(plan, plan.screens, sources), state.usage
        )
        document = _HTML_DOCUMENT.search(reply)
        # An empty string records that the preview was tried, so it is not repeated on every message.
        return document.group(0) if document else ""


def _snapshot(section: Section) -> SourceSnapshot:
    return SourceSnapshot(**section.model_dump(include=set(SourceSnapshot.model_fields)))


def _known(section_ids: list[int], known_ids: set[int]) -> list[int]:
    return [section_id for section_id in dict.fromkeys(section_ids) if section_id in known_ids]


def _with_valid_references(plan: BuildPlan, known_ids: set[int]) -> BuildPlan:
    """Renumber tasks and drop references the model made up."""
    new_ids: dict[str, str] = {}
    for number, task in enumerate(plan.tasks, 1):
        known_dependencies = [task_id for task_id in dict.fromkeys(task.depends_on) if task_id in new_ids]
        task.depends_on = [new_ids[task_id] for task_id in known_dependencies]
        new_ids[task.id] = task.id = f"T{number}"
        task.section_ids = _known(task.section_ids, known_ids)
    return plan


def _describe_coverage(state: ChangeState) -> str:
    coverage = state.coverage
    checked = coverage.total - len(coverage.unchecked_ids)
    direct = sum(impact.level == "direct" for impact in coverage.affected)
    text = (
        f"Checked {checked} of {coverage.total} sections. {direct} must change and "
        f"{len(coverage.affected) - direct} more could be affected."
    )
    if coverage.unchecked_ids:
        text += f" {len(coverage.unchecked_ids)} could not be checked; they are marked in Impact."
    if coverage.unread_ids:
        text += (
            f" {len(coverage.unread_ids)} did not fit in the planner's reading limit; "
            "review them yourself in Impact."
        )
    return text


def _describe_code(code: CodeCheck) -> str:
    missing = [part.name for part in code.parts if not part.files]
    text = f"\n\nCompared it with {code.file_count:,} files of code. "
    if missing:
        return f"{text}Described in the documents but not found in the code: {', '.join(missing)}."
    return text + "Everything this change relies on was found." if code.parts else text.rstrip()


def _describe_plan(plan: BuildPlan, is_revision: bool) -> str:
    count = len(plan.tasks)
    opening = "The plan is updated" if is_revision else "The plan is ready"
    return (
        f"\n\n{opening}: {count} {'task' if count == 1 else 'tasks'}. {plan.summary}\n\n"
        "Tell me what to adjust, or copy it from Prompt."
    )
