import { useEffect, useState } from "react";
import { about, contact, profile, projects, research, showDraftBanner, skills } from "./content";
import { useAuth } from "./auth";
import { MemberArea } from "./components/MemberArea";
import { WelcomeModal } from "./components/WelcomeModal";
import { Waveform } from "./components/Waveform";

const links = [
  ["about", "About"],
  ["skills", "Skills"],
  ["projects", "Projects"],
  ["research", "Research"],
  ["contact", "Contact"],
  ["member", "Member area"],
] as const;

function ExternalLink({ href, children }: { href: string; children: React.ReactNode }) {
  const safe = /^https?:\/\//i.test(href);
  return safe ? (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  ) : (
    <span>{children}</span>
  );
}

export default function App() {
  const { me, welcome } = useAuth();
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const hasContact = contact.email || contact.github || contact.linkedin;

  return (
    <>
      <a className="skip" href="#main">Skip to content</a>
      {showDraftBanner && (
        <p className="draft" role="note">
          Draft content. The owner must verify every starter detail before this site is made public.
        </p>
      )}
      <header className="bar">
        <a className="brand" href="#top" aria-label={`${profile.name}, back to top`}>
          <svg width="28" height="28" viewBox="0 0 64 64" aria-hidden="true">
            <path d="M8 32h8l5-16 8 32 8-26 5 10h14" fill="none" stroke="currentColor" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          <span>{profile.name}</span>
        </a>
        <button className="menu" aria-expanded={open} aria-controls="nav" onClick={() => setOpen((o) => !o)}>
          {open ? "Close menu" : "Menu"}
        </button>
        <nav id="nav" className={open ? "open" : ""} aria-label="Primary">
          {links.map(([id, label]) => (
            <a key={id} href={`#${id}`} onClick={() => setOpen(false)}>
              {id === "member" && me ? `${me.user.display_name.split(" ")[0]}’s account` : label}
            </a>
          ))}
        </nav>
      </header>

      <main id="main">
        <section className="hero" id="top">
          <h1>{profile.name}</h1>
          <p className="lede">{profile.headline}</p>
          <p className="meta">
            {profile.degree}, {profile.institution}, {profile.period}
          </p>
          <div className="cta">
            <a className="btn primary" href="#projects">See my projects</a>
            <a className="btn" href="#member">{me ? "Open my account" : "Create an account"}</a>
          </div>
          <Waveform />
        </section>

        <section id="about" className="block">
          <h2>About</h2>
          <div className="prose">
            {about.map((p) => (
              <p key={p}>{p}</p>
            ))}
          </div>
        </section>

        <section id="skills" className="block">
          <h2>Technical skills</h2>
          <div className="skills">
            {skills.map((g) => (
              <div key={g.group}>
                <h3>{g.group}</h3>
                <ul className="chips">
                  {g.items.map((i) => (
                    <li key={i}>{i}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </section>

        <section id="projects" className="block">
          <h2>Projects</h2>
          {projects.length === 0 ? (
            <p className="empty">Projects will appear here soon.</p>
          ) : (
            <div className="projects">
              {projects.map((p) => (
                <article key={p.name} className="project">
                  <h3>{p.link ? <ExternalLink href={p.link}>{p.name}</ExternalLink> : p.name}</h3>
                  <p>{p.summary}</p>
                  <ul className="chips small">
                    {p.tags.map((t) => (
                      <li key={t}>{t}</li>
                    ))}
                  </ul>
                </article>
              ))}
            </div>
          )}
        </section>

        <section id="research" className="block">
          <h2>Research and publications</h2>
          <article className="research">
            <h3>{research.title}</h3>
            <p>{research.summary}</p>
            <p className="status">Status: {research.status}</p>
            {research.link && <ExternalLink href={research.link}>Read the paper</ExternalLink>}
          </article>
        </section>

        <section id="contact" className="block">
          <h2>Contact</h2>
          {hasContact ? (
            <ul className="contact">
              {contact.email && (
                <li>
                  Email: <a href={`mailto:${contact.email}`}>{contact.email}</a>
                </li>
              )}
              {contact.github && (
                <li>
                  GitHub: <ExternalLink href={contact.github}>{contact.github}</ExternalLink>
                </li>
              )}
              {contact.linkedin && (
                <li>
                  LinkedIn: <ExternalLink href={contact.linkedin}>{contact.linkedin}</ExternalLink>
                </li>
              )}
            </ul>
          ) : (
            <p className="empty">Contact details have not been added yet. The owner can add them in <code>src/content.ts</code>.</p>
          )}
        </section>

        <section id="member" className="block">
          <h2>Member area</h2>
          <MemberArea />
        </section>
      </main>

      <footer className="foot">
        <p>© {new Date().getFullYear()} {profile.name}</p>
      </footer>
      {welcome && <WelcomeModal />}
    </>
  );
}
