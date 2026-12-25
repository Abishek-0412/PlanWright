"""The product's data shapes. Models marked "LLM output" are also the schemas the model must fill."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ItemKind = Literal["feature", "screen", "api", "data", "rule", "integration", "operation"]
ImpactLevel = Literal["direct", "indirect"]
ChangeStatus = Literal["draft", "needs_answers", "planned"]


class Project(BaseModel):
    id: int
    name: str
    is_sample: bool
    created_at: str
    code_path: str | None = None


class Document(BaseModel):
    id: int
    project_id: int
    name: str
    size_bytes: int
    updated_at: str
    section_count: int


class MapItem(BaseModel):
    kind: ItemKind
    name: str = Field(description="Short name as the document uses it, for example 'Order refunds'")


class SectionNote(BaseModel):
    summary: str = Field(description="One or two sentences with the concrete facts, limits and names")
    items: list[MapItem] = Field(description="Things this section defines or constrains. May be empty.")


class Section(BaseModel):
    id: int
    document_id: int
    document: str
    heading: str
    line_start: int
    line_end: int
    text: str
    note: SectionNote | None = None

    @property
    def location(self) -> str:
        return f"{self.document}:{self.line_start}-{self.line_end}"


# LLM output: project map


class MappedSection(SectionNote):
    section_id: int


class MapBatch(BaseModel):
    sections: list[MappedSection] = Field(description="Exactly one entry for every section given")


# LLM output: impact scan


class SectionImpact(BaseModel):
    section_id: int
    level: ImpactLevel
    reason: str


class Verdict(BaseModel):
    # The reason comes first so the model weighs the section before it commits to a level.
    reason: str = Field(
        description="One short sentence naming the exact rule, field or screen touched, "
        "or why it is unrelated"
    )
    level: Literal["none", "indirect", "direct"]


class SectionVerdict(Verdict):
    section_id: int


class ScanBatch(BaseModel):
    verdicts: list[SectionVerdict] = Field(description="Exactly one verdict for every section given")


# LLM output: analysis


class AreaImpact(BaseModel):
    area: str
    kind: ItemKind
    effect: str = Field(description="What changes here, concretely")
    section_ids: list[int]


class DocConflict(BaseModel):
    description: str = Field(description="What disagrees or is out of date, and which side looks right")
    section_ids: list[int]


class GapQuestion(BaseModel):
    id: str = Field(description="q1, q2, ...")
    question: str
    why: str = Field(description="What in the plan depends on the answer")
    options: list[str] = Field(description="Two to four short, distinct answers")
    recommended: str = Field(description="The option to use if the user has no preference; one of options")


class ImpactReport(BaseModel):
    title: str = Field(description="What the change does, under 60 characters, like 'Let guests pay by card'")
    goal: str = Field(description="What users can do afterwards that they cannot do now")
    impacts: list[AreaImpact]
    conflicts: list[DocConflict]


class GapList(BaseModel):
    questions: list[GapQuestion] = Field(description="The most important open decisions, five at most")


class ChangeAnalysis(ImpactReport):
    questions: list[GapQuestion]


# LLM output: comparison with the code


class ReliedOnPart(BaseModel):
    name: str = Field(description="Short name of the existing part, like 'Email reminders'")
    search_terms: list[str] = Field(
        description="One to four distinctive names the code would contain if it exists: a table, library, "
        "function or component. Single words or names, not sentences"
    )


class ReliedOnParts(BaseModel):
    parts: list[ReliedOnPart] = Field(description="Eight at most, the most important first")


class PathFix(BaseModel):
    wrong: str
    right: str = Field(description="The real path copied from <code>, or an empty string if none fits")


class PathFixes(BaseModel):
    fixes: list[PathFix]


# LLM output: plan


class PlannedFile(BaseModel):
    path: str
    is_new: bool = Field(description="True only if this task creates the file")


def _require_every_field(schema: dict[str, Any]) -> None:
    """Models must fill every field, although plans saved before a field existed load without it."""
    schema["required"] = list(schema["properties"])
    for field in schema["properties"].values():
        field.pop("default", None)


class PlanTask(BaseModel):
    model_config = ConfigDict(json_schema_extra=_require_every_field)

    id: str = Field(description="T1, T2, ...")
    title: str
    details: list[str] = Field(description="Concrete steps, naming tables, endpoints, screens and rules")
    depends_on: list[str] = Field(description="Ids of earlier tasks")
    done_when: list[str] = Field(description="Checks that can be observed or run")
    section_ids: list[int]
    files: list[PlannedFile] = Field(
        default=[], description="Files this task edits or creates. Empty when no <code> is given"
    )


class ScreenSpec(BaseModel):
    name: str
    purpose: str
    layout: str
    states: list[str] = Field(description="Each state and what it shows: default, loading, empty, error...")
    behaviour: list[str]


class BuildPlan(BaseModel):
    summary: str
    in_scope: list[str]
    out_of_scope: list[str]
    must_not_change: list[str]
    assumptions: list[str]
    tasks: list[PlanTask]
    screens: list[ScreenSpec] = Field(description="Empty when the change has no user interface")
    risks: list[str]


# Stored state of a change


class SourceSnapshot(BaseModel):
    """A copy, so a finished plan keeps its evidence after its documents are updated."""

    id: int
    document: str
    heading: str
    line_start: int
    line_end: int
    text: str


class Coverage(BaseModel):
    total: int
    unchecked_ids: list[int]
    affected: list[SectionImpact]
    # Affected, but left out of the planner's reading because of the size limit.
    unread_ids: list[int] = []


class CodePart(BaseModel):
    """Something the documents describe, with the files that show it exists. No files means not found."""

    name: str
    # The names looked for or, when a whole section was compared, the ones that are missing.
    search_terms: list[str]
    files: list[str]
    section_id: int | None = None


class CodeCheck(BaseModel):
    file_count: int
    parts: list[CodePart]
    # Paths in the plan that are neither in the code nor marked as new.
    unsettled_paths: list[str] = []


class Usage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0


class ChangeState(BaseModel):
    request: str = ""
    section_ids: list[int] = []
    coverage: Coverage | None = None
    code: CodeCheck | None = None
    analysis: ChangeAnalysis | None = None
    answers: dict[str, str] | None = None
    revisions: list[str] = []
    plan: BuildPlan | None = None
    design_html: str | None = None
    sources: list[SourceSnapshot] = []
    usage: Usage = Usage()

    @property
    def status(self) -> ChangeStatus:
        if self.plan:
            return "planned"
        if self.analysis and self.analysis.questions and self.answers is None:
            return "needs_answers"
        return "draft"


class ChangeMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class Change(BaseModel):
    id: int
    project_id: int
    title: str
    created_at: str
    updated_at: str
    state: ChangeState
