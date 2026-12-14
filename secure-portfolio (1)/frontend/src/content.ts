// ──────────────────────────────────────────────────────────────────────────
// EDIT THIS FILE to change the portfolio text, projects, skills and links.
// Everything marked `verify` is STARTER content: confirm or replace it before
// making the site public. Do not add claims you cannot back up.
// ──────────────────────────────────────────────────────────────────────────

export const showDraftBanner = true; // set to false once you have verified everything

export const profile = {
  name: "Hari Priyaa BR",
  headline: "Building AI systems that work with real speech, real data and real security constraints.", // verify
  degree: "B.Tech Artificial Intelligence and Data Science",
  institution: "St. Joseph’s Institute of Technology, Chennai",
  period: "2023–2027",
};

export const about = [
  `I am an undergraduate studying ${profile.degree} at ${profile.institution} (${profile.period}).`,
  "[Owner: write 2–3 sentences about your interests, what you are learning and what you want to build next.]",
];

export type SkillGroup = { group: string; items: string[] };
export const skills: SkillGroup[] = [
  // verify: starter list. Keep only what you can demonstrate.
  { group: "AI and data", items: ["Machine learning", "Data science", "Speech recognition", "Transformers"] },
  { group: "Backend and security", items: ["Python", "FastAPI", "PostgreSQL", "API security"] },
  { group: "Frontend and delivery", items: ["React", "TypeScript", "Docker", "Nginx"] },
];

export type Project = { name: string; summary: string; tags: string[]; link?: string };
export const projects: Project[] = [
  // verify: replace each summary with a short, accurate description in your own words.
  { name: "PhishGuard", summary: "[Owner: describe what PhishGuard does, your role, and the outcome.]", tags: ["Security"] },
  { name: "ARC API Gateway", summary: "[Owner: describe the gateway, what it protects or routes, and your role.]", tags: ["API", "Security"] },
  {
    name: "Secure Healthcare Data Exchange Platform",
    summary: "[Owner: describe the platform, how data is protected, and your role.]",
    tags: ["Security", "Healthcare data"],
  },
];

export const research = {
  title: "Dialect-Aware Tamil Automatic Speech Recognition Using Multilingual Transformers",
  status: "[Owner: state the real status, for example “in progress”. Do not claim acceptance or publication unless it has happened.]",
  summary: "[Owner: two sentences on the problem, the approach and what you have done so far.]",
  link: undefined as string | undefined,
};

export const contact = {
  // Replace the placeholders with real details. Leave a field empty to hide it.
  email: "", // e.g. "name@example.com"
  github: "", // e.g. "https://github.com/your-username"
  linkedin: "", // e.g. "https://www.linkedin.com/in/your-profile"
};
