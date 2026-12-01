import { ArrowRight, Check, CircleDot, GitMerge, GitPullRequest, Moon, Sun } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { SignInButton } from "../components/SignInButton";
import { Wordmark } from "../components/shell/Wordmark";
import { ButtonLink, CheckList, CheckRow } from "../components/ui";
import { getStoredToken } from "../lib/api";
import { COMPLETION_GATE } from "../lib/capabilities";
import { useTheme } from "../lib/theme";

/* ---------------------------------------------------------------------------
   The ticket and its acceptance criteria are the real tinydb scenario (TINY-1).
   The learner's code, the hint and the review are an illustration, and the
   page labels them as an example.
   ------------------------------------------------------------------------- */

type DiffLine = { n: number; kind: "ctx" | "add"; code: string; notes?: number[] };

const DIFF: DiffLine[] = [
  { n: 40, kind: "ctx", code: "def subtract(field, n):" },
  { n: 41, kind: "ctx", code: '    """Subtract ``n`` from a given field in the document."""' },
  { n: 42, kind: "ctx", code: "    def transform(doc):" },
  { n: 43, kind: "ctx", code: "        doc[field] -= n" },
  { n: 44, kind: "ctx", code: "    return transform" },
  { n: 45, kind: "ctx", code: "" },
  { n: 46, kind: "add", code: "def divide(field, n):", notes: [3] },
  { n: 47, kind: "add", code: '    """Divide a given field by ``n``."""' },
  { n: 48, kind: "add", code: "    def transform(doc):" },
  { n: 49, kind: "add", code: "        doc[field] = doc[field] / n if n else 0", notes: [1, 2] },
  { n: 50, kind: "add", code: "    return transform" },
  { n: 51, kind: "add", code: "" },
  { n: 52, kind: "ctx", code: "def increment(field):" },
  { n: 53, kind: "ctx", code: '    """Increment a given field in the document by 1."""' },
  { n: 54, kind: "ctx", code: "    def transform(doc):" },
  { n: 55, kind: "ctx", code: "        doc[field] += 1" },
  { n: 56, kind: "ctx", code: "    return transform" },
];

const NOTES = [
  {
    id: 1,
    kind: "Test failed",
    title: "Dividing by zero changed the document",
    body: "The ticket says this should raise ZeroDivisionError and leave the document alone. Your code set the field to 0.",
  },
  {
    id: 2,
    kind: "Hint",
    title: "Where to look",
    body: "Read this line next to the ticket's last acceptance criterion. What should happen when n is 0?",
  },
  {
    id: 3,
    kind: "Review",
    title: "Paused until the tests pass",
    body: "Push a fix and ask for review again.",
  },
];

const PAINS = [
  "You finished the course. You've never opened a codebase someone else wrote.",
  "You've solved a hundred practice problems. Nobody has ever reviewed your code.",
  "Every job post asks for experience you have no way to get.",
];

const STEPS = [
  {
    title: "Pick a ticket",
    body: "Real tasks from real open-source projects, written like the tickets you'll get on a team: what's wrong, what done looks like, how long it should take.",
  },
  {
    title: "Work on it your way",
    body: "You get your own copy of the project. Use your editor, your terminal, your branches. When you're stuck, ask, and you get a hint instead of the answer.",
  },
  {
    title: "Ask for review",
    body: "Open a pull request. Your code gets tested, then read line by line. You find out exactly what's wrong and why, the way a good senior engineer would tell you.",
  },
  {
    title: "Ship it",
    body: "Fix what needs fixing and merge. The ticket is done, and your skill profile shows what you're good at and what to work on next.",
  },
];

const NEVER = [
  "Write your code for you.",
  "Hand you the answer when you're stuck.",
  "Tell you it's fine when it isn't.",
  "Score you without saying why.",
];

const GAINS = [
  {
    title: "Real work you can talk about",
    body: "Tickets in real codebases, a pull request, review comments you answered. That's the story interviewers ask for.",
  },
  {
    title: "A clear picture of your skills",
    body: "Six skills, from correctness to communication. Every score links to the review it came from.",
  },
  {
    title: "The habits teams expect",
    body: "Reading a ticket properly, asking good questions, taking feedback and pushing a better version.",
  },
];

const PROJECTS = [
  { repo: "msiemens/tinydb", about: "A small document database in Python.", status: "Tickets available", open: true },
  { repo: "miguelgrinberg/microblog", about: "The Flask Mega-Tutorial app.", status: "Coming later", open: false },
  { repo: "fastapi/full-stack-fastapi-template", about: "FastAPI, React and PostgreSQL.", status: "Coming later", open: false },
];

/* ------------------------------------------------------------------------- */

function ThemeSwitch() {
  const { theme, toggle } = useTheme();
  const next = theme === "dark" ? "light" : "dark";
  return (
    <button
      type="button"
      className="icon-button"
      onClick={toggle}
      aria-label={`Switch to ${next} theme`}
      title={`Switch to ${next} theme`}
    >
      {theme === "dark" ? <Sun className="icon" aria-hidden="true" /> : <Moon className="icon" aria-hidden="true" />}
    </button>
  );
}

function Callout({ n }: { n: number }) {
  return (
    <span className="callout mono" aria-hidden="true">
      {n}
    </span>
  );
}

/** The hero proof: a learner's change with the review pinned to the lines it is about. */
function ReviewedDiff() {
  return (
    <figure className="sheet" aria-labelledby="sheet-caption">
      <header className="sheet-head">
        <span className="sheet-pr">
          <GitPullRequest className="icon" aria-hidden="true" />
          <span className="mono sheet-key">TINY-1</span>
          <span className="sheet-pr-title">Add a numeric division update operation</span>
        </span>
        <span className="sheet-file mono">tinydb/operations.py</span>
      </header>

      <div className="sheet-body">
        <ol className="diff" aria-label="The learner's change to tinydb/operations.py" tabIndex={0}>
          {DIFF.map((line) => (
            <li key={line.n} className="diff-line" data-kind={line.kind}>
              <span className="diff-n mono" aria-hidden="true">
                {line.n}
              </span>
              <span className="diff-sign mono" aria-hidden="true">
                {line.kind === "add" ? "+" : ""}
              </span>
              <code className="diff-code">
                {line.code || " "}
                {line.kind === "add" && <span className="sr-only"> (added)</span>}
              </code>
              {line.notes && (
                <span className="diff-leader" style={{ "--i": line.notes[0] } as React.CSSProperties}>
                  <span className="callouts">
                    {line.notes.map((n) => (
                      <Callout key={n} n={n} />
                    ))}
                  </span>
                </span>
              )}
            </li>
          ))}
        </ol>

        <ol className="notes" aria-label="Review notes">
          {NOTES.map((note) => (
            <li key={note.id} className="note">
              <Callout n={note.id} />
              <div className="note-body">
                <p className="note-kind">
                  <span className="sr-only">
                    Note {note.id}, line {DIFF.find((l) => l.notes?.includes(note.id))?.n}:{" "}
                  </span>
                  {note.kind}
                </p>
                <p className="note-title">{note.title}</p>
                <p className="note-text">{note.body}</p>
              </div>
            </li>
          ))}
        </ol>
      </div>

      <figcaption id="sheet-caption" className="sheet-foot">
        <span>An example first attempt, with the feedback a learner gets.</span>
        <span className="mono">tinydb · TINY-1</span>
      </figcaption>
    </figure>
  );
}

function StepArtifact({ index }: { index: number }) {
  switch (index) {
    case 0:
      return (
        <div className="artifact-ticket">
          <span className="mono muted">TINY-1</span>
          <span className="artifact-ticket-title">Add a numeric division update operation</span>
          <span className="artifact-ticket-meta">
            <span>Feature</span>
            <span>Junior</span>
            <span className="mono">45 min</span>
          </span>
        </div>
      );
    case 1:
      return (
        <div className="artifact-chat">
          <p className="chat-line chat-you">
            <span className="chat-who">You</span>I check if n is zero, but the test still fails. Why?
          </p>
          <p className="chat-line chat-ai">
            <span className="chat-who">Hint</span>Look at what your function does when n is 0. Then read the last line
            of the ticket again.
          </p>
        </div>
      );
    case 2:
      return (
        <div className="artifact-review">
          <p className="artifact-comment">
            <span className="comment-kind">Blocking</span>
            Returning 0 hides the error. The ticket asks for ZeroDivisionError and an unchanged document.
          </p>
          <CheckList label="Example acceptance checks">
            <CheckRow kind="pass" label="Integer and fractional divisors work" />
            <CheckRow kind="fail" label="Zero raises ZeroDivisionError, document unchanged" />
          </CheckList>
        </div>
      );
    default:
      return (
        <div className="artifact-ship">
          <p className="artifact-merged">
            <GitMerge className="icon" aria-hidden="true" />
            Merged. Ticket done.
          </p>
          <ul className="artifact-gate">
            {COMPLETION_GATE.map((line) => (
              <li key={line}>
                <Check className="icon" aria-hidden="true" />
                {line}
              </li>
            ))}
          </ul>
        </div>
      );
  }
}

/** Four steps. The track follows the step in view. */
function Steps() {
  const [active, setActive] = useState(0);
  const refs = useRef<(HTMLElement | null)[]>([]);

  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries.find((entry) => entry.isIntersecting);
        if (visible) setActive(Number((visible.target as HTMLElement).dataset.index));
      },
      { rootMargin: "-45% 0px -45% 0px" },
    );
    refs.current.forEach((el) => el && observer.observe(el));
    return () => observer.disconnect();
  }, []);

  return (
    <div className="gates">
      <ol className="track" aria-hidden="true">
        {STEPS.map((step, index) => (
          <li key={step.title} data-state={index < active ? "done" : index === active ? "current" : "pending"}>
            <span className="track-mark mono">{index < active ? <Check className="icon" /> : index + 1}</span>
            <span className="track-label">{step.title}</span>
          </li>
        ))}
      </ol>
      <ol className="gate-steps">
        {STEPS.map((step, index) => (
          <li
            key={step.title}
            ref={(el) => {
              refs.current[index] = el;
            }}
            data-index={index}
            data-active={index === active}
            className="gate-step"
          >
            <span className="gate-num mono">Step {index + 1}</span>
            <h3 className="gate-step-title">{step.title}</h3>
            <p className="gate-step-body">{step.body}</p>
            <div className="gate-artifact">
              <StepArtifact index={index} />
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}

export function LandingPage() {
  const signedIn = Boolean(getStoredToken());
  const cta = signedIn ? (
    <ButtonLink variant="primary" to="/home">
      Open your workspace
      <ArrowRight className="icon" aria-hidden="true" />
    </ButtonLink>
  ) : (
    <SignInButton label="Start with GitHub" />
  );

  return (
    <div className="lp">
      <header className="lp-nav">
        <Wordmark />
        <nav aria-label="Sections" className="lp-links">
          <a href="#how">How it works</a>
          <a href="#help">How the AI helps</a>
          <a href="#projects">Projects</a>
        </nav>
        <div className="lp-actions">
          <ThemeSwitch />
          {signedIn ? <ButtonLink to="/home">Open workspace</ButtonLink> : <ButtonLink to="/sign-in">Sign in</ButtonLink>}
        </div>
      </header>

      <main>
        <section className="lp-hero" aria-labelledby="hero-title">
          <h1 id="hero-title" className="lp-display">
            Get the experience before the job.
          </h1>
          <div className="lp-hero-row">
            <p className="lp-lede">
              Work real tickets on real open-source projects, open pull requests, and get reviewed the way a team would
              review you. AI coaches you and checks your work. You write the code.
            </p>
            <div className="lp-hero-cta">
              {cta}
              <p className="muted t-body-sm">Your first ticket takes about 45 minutes.</p>
            </div>
          </div>
          <ReviewedDiff />
        </section>

        <section className="lp-section" aria-labelledby="pain-title">
          <h2 id="pain-title" className="lp-h2 lp-pain-title">
            Your first code review shouldn't happen at your first job.
          </h2>
          <ul className="pains">
            {PAINS.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
          <p className="lp-section-lede">
            DevSim AI gives you the part of the job that courses skip: someone else's code, a real task, and honest
            feedback while mistakes are still cheap.
          </p>
        </section>

        <section id="how" className="lp-section" aria-labelledby="how-title">
          <div className="lp-section-head">
            <h2 id="how-title" className="lp-h2">
              How it works
            </h2>
            <p className="lp-section-lede">The same loop you'll run every week on a real team.</p>
          </div>
          <Steps />
        </section>

        <section id="help" className="lp-section" aria-labelledby="help-title">
          <div className="lp-section-head">
            <h2 id="help-title" className="lp-h2">
              Help, not answers.
            </h2>
            <p className="lp-section-lede">
              You learn by doing it yourself, so the AI coaches and reviews and leaves the work to you. It will never:
            </p>
          </div>
          <ul className="never">
            {NEVER.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </section>

        <section className="lp-section" aria-labelledby="gains-title">
          <h2 id="gains-title" className="lp-h2">
            What you walk away with
          </h2>
          <ul className="gains">
            {GAINS.map((gain) => (
              <li key={gain.title} className="gain">
                <h3 className="gain-title">{gain.title}</h3>
                <p>{gain.body}</p>
              </li>
            ))}
          </ul>
        </section>

        <section id="projects" className="lp-section" aria-labelledby="projects-title">
          <div className="lp-section-head">
            <h2 id="projects-title" className="lp-h2">
              Real projects, not toy exercises.
            </h2>
            <p className="lp-section-lede">
              Every ticket comes from an open-source project people actually use. You work in your own private copy, so
              nothing you push ever reaches the original.
            </p>
          </div>
          <ol className="projects">
            {PROJECTS.map((project, index) => (
              <li key={project.repo} className="project" data-open={project.open}>
                <span className="project-num mono">{String(index + 1).padStart(2, "0")}</span>
                <span className="project-repo mono">{project.repo}</span>
                <span className="project-about">{project.about}</span>
                <span className="project-status">
                  {project.open ? (
                    <Check className="icon" aria-hidden="true" />
                  ) : (
                    <CircleDot className="icon" aria-hidden="true" />
                  )}
                  {project.status}
                </span>
              </li>
            ))}
          </ol>
        </section>

        <section className="lp-close" aria-labelledby="close-title">
          <h2 id="close-title" className="lp-display lp-close-title">
            Start your first ticket today.
          </h2>
          <div className="lp-close-row">
            <p className="lp-lede">Sign in with GitHub, pick a ticket, and open your first pull request.</p>
            {cta}
          </div>
        </section>
      </main>

      <footer className="lp-footer">
        <Wordmark />
        <p className="muted t-body-sm">Built for the AI Summit 2026 Hackathon.</p>
        <Link className="t-body-sm" to="/sign-in">
          Sign in
        </Link>
      </footer>
    </div>
  );
}
