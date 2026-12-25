/** The home page’s example: a team workspace product adds guest access. Written by hand. */

export type Level = "direct" | "indirect" | "none";

export const PROJECT = "Team workspace";
export const REQUEST = "Let customers invite guests who only see the projects shared with them.";

/** The letters are topics. Two sections that share one affect each other. */
export type Section = [title: string, level: Level, topics: string];

export const DOCUMENTS: Array<{ name: string; sections: Section[] }> = [
  {
    name: "product.md",
    sections: [
      ["Introduction", "none", ""],
      ["Workspaces", "indirect", "p"],
      ["Roles", "direct", "rsp"],
      ["Projects", "indirect", "p"],
      ["Search", "direct", "sp"],
      ["Notifications", "indirect", "n"],
      ["Onboarding", "none", ""],
    ],
  },
  {
    name: "billing.md",
    sections: [
      ["Plans", "direct", "rb"],
      ["Seats", "direct", "rb"],
      ["Invoices", "none", "b"],
      ["Trials", "none", "b"],
    ],
  },
  {
    name: "api.md",
    sections: [
      ["Authentication", "none", ""],
      ["Invitations", "direct", "ri"],
      ["Projects", "indirect", "p"],
      ["Errors", "indirect", "i"],
      ["Webhooks", "none", "n"],
      ["Rate limits", "none", ""],
    ],
  },
  {
    name: "interface.md",
    sections: [
      ["Style", "none", ""],
      ["Share dialog", "direct", "ip"],
      ["Members page", "indirect", "r"],
      ["Settings", "none", "b"],
    ],
  },
];

/** Each finding becomes the task at the same place in TASKS. */
export const IMPACTS: Array<{ area: string; source: string; effect: string }> = [
  { area: "Roles", source: "product.md", effect: "Needs a guest role that sees shared projects only." },
  { area: "Search", source: "product.md", effect: "Must not return projects a guest can’t open." },
  { area: "Invitations", source: "api.md", effect: "Has to invite someone to one project, not the workspace." },
  { area: "Seats", source: "billing.md", effect: "Has to say whether a guest uses a paid seat." },
  { area: "Share dialog", source: "interface.md", effect: "Gets an “Invite as guest” choice." },
];

/** Has to change too, but as part of another section’s task. */
export const SHARED_IMPACT = { area: "Plans", source: "billing.md", effect: "Has to say which plans include guests." };

export const CONFLICT = [
  {
    section: "Seats",
    source: "billing.md",
    quote: "Every active person in a workspace uses a paid seat.",
    task: "Add guests to the seat count",
    check: "Adding a guest adds one seat to the next invoice",
  },
  {
    section: "Roles",
    source: "product.md",
    quote: "Guests are free on the Team plan.",
    task: "Leave guests out of the seat count",
    check: "Adding a guest doesn’t change the next invoice",
  },
];

export const QUESTION = {
  text: "What can a guest do in a shared project?",
  why: "Sets the permission checks and what the project screen shows.",
  options: [
    { label: "View only", rule: "view" },
    { label: "View and comment", rule: "view and comment on" },
    { label: "Edit", rule: "view, comment on and edit" },
  ],
  suggested: 1,
};

export const TASKS: Array<{
  title: string;
  file: string;
  isNew?: boolean;
  check: string;
  isSeatTask?: boolean;
}> = [
  {
    title: "Add the guest role",
    file: "db/migrations/014_guests.sql",
    isNew: true,
    check: "Existing members keep their roles",
  },
  {
    title: "Limit search to shared projects",
    file: "api/search.ts",
    check: "A guest’s search never returns an unshared project",
  },
  { title: "Invite guests through the API", file: "api/invitations.ts", check: "Inviting the same person twice sends one email" },
  { title: "Leave guests out of the seat count", file: "billing/seats.ts", isSeatTask: true, check: "Adding a guest doesn’t change the next invoice" },
  { title: "Add guests to the share dialog", file: "web/ShareDialog.tsx", check: "The flow works with a keyboard" },
];

export const PARTS: Array<{ name: string; looked: string; file?: string }> = [
  { name: "Invitations", looked: "/api/invitations", file: "api/invitations.ts" },
  { name: "Seats", looked: "seats, seat_limit", file: "billing/seats.ts" },
  { name: "Share dialog", looked: "ShareDialog", file: "web/ShareDialog.tsx" },
  { name: "Notifications", looked: "digest_jobs" },
];
