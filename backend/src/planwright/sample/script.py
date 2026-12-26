"""Hand-written model replies for the sample project. They stand in for a model in the demo and tests."""

import re
from collections.abc import AsyncIterator
from pathlib import Path

from pydantic import BaseModel

from planwright.domain import (
    BuildPlan,
    ChangeMessage,
    GapList,
    ImpactReport,
    MapBatch,
    PathFixes,
    ReliedOnParts,
    ScanBatch,
    Usage,
    Verdict,
)
from planwright.llm.ports import ModelRole

REQUEST = "Let members renew a loan themselves from the My loans screen, so they stop phoning the desk."

_SECTION_TAG = re.compile(
    r'<section id="(\d+)" document="([^"]+)" heading="([^"]+)">\n(.*?)\n</section>', re.S
)

EXPECTED_IMPACT = {
    "Borrowing": ("direct", "Sets the 21-day loan length that a renewal extends."),
    "Reservations": ("direct", "Renewing a reserved title would make the people in the queue wait longer."),
    "Loans table": ("direct", "Needs a renewal count, and its default loan length disagrees with the spec."),
    "Member endpoints": ("direct", "Members need a new endpoint to renew a loan."),
    "My loans screen": ("direct", "Gets the Renew action and its unavailable states."),
    "Members": ("indirect", "Suspended members cannot borrow, so they should not be able to renew."),
    "Reminders": ("indirect", "Reminders must follow the new due date."),
    "Errors": ("indirect", "Refused renewals must use the 409 and 404 conventions."),
    "Reminder job": ("indirect", "reminders_sent could block the reminder for the renewed due date."),
    "Messages": ("indirect", "Defines where the success and error messages appear."),
    "Style": ("indirect", "Defines the button style and the rule that status is written in words."),
}

_KINDS = {
    "Members": ("rule", "Suspended members"),
    "Borrowing": ("rule", "Loan length and limit"),
    "Returns": ("feature", "Returns"),
    "Reservations": ("feature", "Reservations"),
    "Reminders": ("feature", "Due date emails"),
    "Opening hours": ("feature", "Opening hours"),
    "Loans table": ("data", "loans"),
    "Reservations table": ("data", "reservations"),
    "Member endpoints": ("api", "/api/me"),
    "Errors": ("rule", "Error format"),
    "Reminder job": ("operation", "Reminder job"),
    "Backups": ("operation", "Nightly backup"),
    "Style": ("rule", "Visual style"),
    "My loans screen": ("screen", "My loans"),
    "Messages": ("rule", "Message placement"),
    "Desk screen": ("screen", "Desk"),
}


def _analysis(ids: dict[str, int]) -> dict:
    return {
        "title": "Let members renew loans",
        "goal": "Members can extend an open loan from My loans without contacting the desk.",
        "impacts": [
            {
                "area": "Loan renewal",
                "kind": "rule",
                "effect": "New rule: an open loan can be extended when nobody is waiting for the title "
                "and the member is not suspended.",
                "section_ids": [ids["Borrowing"], ids["Reservations"], ids["Members"]],
            },
            {
                "area": "loans",
                "kind": "data",
                "effect": "Needs a count of renewals to enforce the limit.",
                "section_ids": [ids["Loans table"]],
            },
            {
                "area": "Member API",
                "kind": "api",
                "effect": "New endpoint to renew a loan. My loans also needs to say whether a loan can be "
                "renewed and why not.",
                "section_ids": [ids["Member endpoints"], ids["Errors"]],
            },
            {
                "area": "My loans",
                "kind": "screen",
                "effect": "Each row gets a Renew button, or the reason renewal is unavailable.",
                "section_ids": [ids["My loans screen"], ids["Messages"], ids["Style"]],
            },
            {
                "area": "Reminder emails",
                "kind": "operation",
                "effect": "A renewed loan must get a fresh reminder before its new due date.",
                "section_ids": [ids["Reminder job"], ids["Reminders"]],
            },
        ],
        "conflicts": [
            {
                "description": "The product spec says a loan lasts 21 days, but the loans table defaults to "
                "14. The plan uses 21 days from the spec; check the live default before building.",
                "section_ids": [ids["Borrowing"], ids["Loans table"]],
            }
        ],
        "questions": [
            {
                "id": "q1",
                "question": "How many times can a member renew the same loan?",
                "why": "Sets the limit in the renewal rule and the message shown when it is reached.",
                "options": ["Once", "Twice", "No limit"],
                "recommended": "Twice",
            },
            {
                "id": "q2",
                "question": "Can an overdue loan be renewed?",
                "why": "Decides whether overdue rows show the Renew button.",
                "options": ["No, return it to the desk", "Yes, within 7 days", "Yes, always"],
                "recommended": "No, return it to the desk",
            },
            {
                "id": "q3",
                "question": "What does the new due date count from?",
                "why": "Changes the date calculation and what the member sees before confirming.",
                "options": ["The current due date", "The day of renewal"],
                "recommended": "The current due date",
            },
        ],
    }


def _plan(ids: dict[str, int], decisions: str) -> dict:
    limit = "one renewal" if "same loan? Once" in decisions else "two renewals"
    if "same loan? No limit" in decisions:
        limit = "unlimited renewals"
    return {
        "summary": f"Members can extend an open loan by 21 days from My loans, with {limit} per loan, unless "
        "someone is waiting for the title.",
        "in_scope": [
            "Renewing one open loan at a time from My loans",
            "Showing why a loan cannot be renewed",
            "Reminder emails for the new due date",
        ],
        "out_of_scope": ["Renewing from the desk screen", "Renewing all loans at once", "Fines"],
        "must_not_change": [
            "The limit of five open loans",
            "Reservation order and the three-day hold shelf rule",
            "Reminders for loans that were not renewed",
        ],
        "assumptions": ["A renewal adds 21 days, the loan length in the product spec"],
        "tasks": [
            {
                "id": "T1",
                "title": "Store renewals on loans",
                "details": [
                    "Add `renewal_count` to `loans`: integer, not null, default 0, never negative",
                    "Check the live default of `due_on`. If it is 14 days, report it; do not change it here",
                ],
                "depends_on": [],
                "done_when": [
                    "The migration runs on a copy with existing loans, and every loan has a count of 0",
                    "The migration can be rolled back",
                ],
                "section_ids": [ids["Loans table"], ids["Borrowing"]],
            },
            {
                "id": "T2",
                "title": "Add the renewal rule",
                "details": [
                    f"Allow {limit} per loan, and only while the loan is open and not overdue",
                    "Refuse when the title has a `waiting` reservation or the member is suspended",
                    "Set the new `due_on` to the current `due_on` plus 21 days",
                    "Check and update in one transaction with the loan row locked, so two taps renew once",
                ],
                "depends_on": ["T1"],
                "done_when": [
                    "Tests cover an allowed renewal and each reason for refusal",
                    "Two renewals sent at the same moment add 21 days once",
                ],
                "section_ids": [ids["Borrowing"], ids["Reservations"], ids["Members"]],
            },
            {
                "id": "T3",
                "title": "Expose renewal in the member API",
                "details": [
                    "Add `POST /api/me/loans/:id/renew`, returning the updated loan",
                    "Return 409 with a code for each refusal: `reserved`, `limit_reached`, `overdue`, "
                    "`suspended`",
                    "Return 404 for a loan that belongs to another member",
                    "Add `can_renew` and `renewal_block` to each loan in `GET /api/me/loans`",
                ],
                "depends_on": ["T2"],
                "done_when": [
                    "API tests cover success, all four 409 codes, and 404 for another member's loan",
                    "Existing fields in `GET /api/me/loans` are unchanged",
                ],
                "section_ids": [ids["Member endpoints"], ids["Errors"]],
            },
            {
                "id": "T4",
                "title": "Send reminders for the new date",
                "details": [
                    "Make the `reminders_sent` check include the due date, so a renewed loan gets a new "
                    "reminder",
                ],
                "depends_on": ["T2"],
                "done_when": [
                    "A loan reminded before renewal is reminded again two days before its new due date",
                    "Running the job twice in one day sends one email",
                ],
                "section_ids": [ids["Reminder job"], ids["Reminders"]],
            },
            {
                "id": "T5",
                "title": "Add Renew to My loans",
                "details": [
                    "Show a Renew button on loans where `can_renew` is true, with the new date beside it",
                    "Otherwise show the reason in words in the same place",
                    "After success, update the row and show the message at the top of the list",
                ],
                "depends_on": ["T3"],
                "done_when": [
                    "Each state in the screen description can be reached and matches it",
                    "The flow works with a keyboard, and the success message is announced",
                ],
                "section_ids": [ids["My loans screen"], ids["Messages"], ids["Style"]],
            },
        ],
        "screens": [
            {
                "name": "My loans",
                "purpose": "See what is due and extend it in one step.",
                "layout": "The existing list. The action sits at the end of each row, below the due date on "
                "phones.",
                "states": [
                    'Can renew: a Renew button and "New date: 2 February"',
                    'Renewing: the button is disabled and says "Renewing"',
                    'Renewed: the new due date and "Renewed until 2 February" at the top of the list',
                    'Reserved: "Someone is waiting for this book"',
                    'Limit reached: "No renewals left"',
                    'Failed: "Could not renew. Try again." next to the button',
                ],
                "behaviour": [
                    "Renewing needs no confirmation, because the new date is visible beforehand",
                    "Focus stays on the row after renewing",
                ],
            }
        ],
        "risks": [
            "If the live loan length is 14 days, a 21-day renewal is longer than the first loan",
            "A reservation made between loading the list and tapping Renew must still win",
        ],
    }


class ScriptedModel:
    async def fill[T: BaseModel](
        self, role: ModelRole, schema: type[T], system: str, prompt: str, usage: Usage
    ) -> T:
        sections = [
            (int(section_id), heading.split(" > ")[-1], text)
            for section_id, _, heading, text in _SECTION_TAG.findall(prompt)
        ]
        ids = {heading: section_id for section_id, heading, _ in sections}
        replies = {
            MapBatch: lambda: {"sections": [_note(*section) for section in sections]},
            ScanBatch: lambda: {
                "verdicts": [
                    {"section_id": section_id, "level": level, "reason": reason}
                    for name, section_id in ids.items()
                    for level, reason in [EXPECTED_IMPACT.get(name, ("none", "Unrelated to renewing."))]
                ]
            },
            Verdict: lambda: next(
                {"level": level, "reason": reason}
                for level, reason in [EXPECTED_IMPACT.get(sections[0][1], ("none", "Unrelated to renewing."))]
            ),
            ImpactReport: lambda: _analysis(ids),
            GapList: lambda: _analysis(ids),
            BuildPlan: lambda: _plan(ids, prompt),
            ReliedOnParts: lambda: {
                "parts": [
                    {"name": "Loans", "search_terms": ["loans"]},
                    {"name": "Desk screen", "search_terms": ["desk", "renewal_job"]},
                    {"name": "Reminder job", "search_terms": ["reminders_sent"]},
                ]
            },
            PathFixes: lambda: {"fixes": []},
        }
        return schema.model_validate(replies[schema]())

    async def write(self, role: ModelRole, system: str, prompt: str, usage: Usage) -> str:
        return Path(__file__).with_name("design.html").read_text()

    async def stream(self, system: str, messages: list[ChangeMessage], usage: Usage) -> AsyncIterator[str]:
        for word in "A loan lasts 21 days, and a member can hold five at a time [1].".split(" "):
            yield word + " "


def _note(section_id: int, heading: str, text: str) -> dict:
    items = [{"kind": _KINDS[heading][0], "name": _KINDS[heading][1]}] if heading in _KINDS else []
    first_sentence = text.strip().split(". ")[0].rstrip(".") + "."
    return {"section_id": section_id, "summary": first_sentence, "items": items}
