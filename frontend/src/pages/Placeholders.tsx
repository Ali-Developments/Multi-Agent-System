import * as Progress from "@radix-ui/react-progress";
import { useQuery } from "@tanstack/react-query";
import { lazy, Suspense } from "react";
import { ArrowRight, Moon, Sun, Volume2, VolumeX } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { Button, ButtonLink, ErrorPanel, TitleBlock } from "../components/ui";
import { api, setStoredToken } from "../lib/api";
import { useMe } from "../lib/auth";
import { useSoundSetting } from "../lib/sound";
import { useTourLauncher } from "../lib/tour";
import { useTheme } from "../lib/theme";
import type { RubricCategoryScore } from "../types/api";
import { PageHead } from "./PageHead";

const SkillRadar = lazy(() => import("../components/SkillRadar"));

const CATEGORIES: { key: string; label: string; weight: number; about: string }[] = [
  { key: "functional_correctness", label: "Correctness", weight: 35, about: "Your code does what the ticket asks, and the tests pass." },
  { key: "code_quality", label: "Code quality", weight: 20, about: "Easy to read, and fits the project's style." },
  { key: "testing", label: "Testing", weight: 15, about: "The tests you add for your change." },
  { key: "problem_solving", label: "Problem solving", weight: 15, about: "What you tried before asking for help." },
  { key: "communication", label: "Communication", weight: 10, about: "Your pull request description and how you answer comments." },
  { key: "workflow_discipline", label: "Workflow", weight: 5, about: "Clean branches, clear commits, sensible review requests." },
];

export function PerformancePage() {
  const history = useQuery({ queryKey: ["evaluations"], queryFn: api.listMyEvaluations });
  const latest = history.data?.[0];
  const scores = (latest?.assessment.categories ?? {}) as Record<string, RubricCategoryScore | undefined>;

  return (
    <>
      <PageHead title="Performance">
        Six skills, each scored from your reviews. Click into a review to see why you got a score.
      </PageHead>

      {history.isError && (
        <ErrorPanel title="Could not load your results" action={<Button onClick={() => history.refetch()}>Try again</Button>}>
          The server did not answer. Check your connection, then try again.
        </ErrorPanel>
      )}

      <div className="split">
        <section className="panel" aria-labelledby="skills-title">
          <div className="section-row">
            <h2 id="skills-title" className="t-title">
              Skill profile
            </h2>
            <span className="muted t-body-sm">{latest ? `From ${latest.task_title}` : "No reviewed tickets yet"}</span>
          </div>
          <Suspense fallback={<div className="radar skeleton" aria-hidden="true" />}>
            <SkillRadar
              data={CATEGORIES.map((category) => ({
                skill: category.label,
                score: Math.round(scores[category.key]?.score ?? 0),
              }))}
            />
          </Suspense>
          {!latest && <p className="muted t-body-sm radar-note">Your shape fills in as your tickets get reviewed.</p>}
          <ul className="score-list">
            {CATEGORIES.map((category) => {
              const result = scores[category.key];
              const score = typeof result?.score === "number" ? Math.round(result.score) : null;
              return (
                <li key={category.key} className="score-row">
                  <div className="score-text">
                    <span className="score-label">{category.label}</span>
                    <span className="muted t-body-sm">{category.about}</span>
                  </div>
                  <span className="score-weight mono">{category.weight}%</span>
                  <Progress.Root className="score-meter" value={score ?? 0} max={100} aria-label={`${category.label} score`}>
                    <Progress.Indicator className="score-fill" style={{ transform: `translateX(-${100 - (score ?? 0)}%)` }} />
                  </Progress.Root>
                  <span className="score-value mono">{score === null ? "Not scored yet" : `${score} / 100`}</span>
                </li>
              );
            })}
          </ul>
        </section>

        <section className="panel" aria-labelledby="history-title">
          <h2 id="history-title" className="t-title panel-title">
            Reviewed tickets
          </h2>
          {history.isPending && <p className="muted">Loading…</p>}
          {history.isSuccess && history.data.length === 0 && (
            <div className="stack-sm">
              <p>Finish your first review and your results show up here.</p>
              <ButtonLink to="/tickets">
                Pick a ticket <ArrowRight className="icon" aria-hidden="true" />
              </ButtonLink>
            </div>
          )}
          {history.isSuccess && history.data.length > 0 && (
            <ol className="history">
              {history.data.map((item) => (
                <li key={item.id} className="history-row">
                  <span className="history-title">{item.task_title}</span>
                  <span className="muted t-body-sm mono">
                    Attempt {item.attempt_number} · {new Date(item.created_at).toLocaleDateString()}
                  </span>
                  <span className="mono">
                    {typeof item.assessment.aggregate === "number" ? `${Math.round(item.assessment.aggregate)} / 100` : "Not scored"}
                  </span>
                </li>
              ))}
            </ol>
          )}
        </section>
      </div>
    </>
  );
}

export function ProfilePage() {
  const me = useMe();
  const { theme, toggle } = useTheme();
  const sound = useSoundSetting();
  const launchTour = useTourLauncher();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  return (
    <>
      <PageHead title="Profile" />
      <div className="profile">
        <section className="stack-sm" aria-labelledby="account-title">
          <h2 id="account-title" className="t-title">
            Account
          </h2>
          {me.data ? (
            <TitleBlock
              cells={[
                { label: "Name", value: me.data.name, wide: true },
                {
                  label: "GitHub",
                  value: me.data.github_login ? `@${me.data.github_login}` : "Not linked",
                  mono: true,
                },
              ]}
            />
          ) : (
            <div className="panel skeleton" aria-busy="true" aria-label="Loading account">
              <span />
              <span />
            </div>
          )}
        </section>

        <section className="panel setting" aria-labelledby="theme-title">
          <div>
            <h2 id="theme-title" className="setting-title">
              Appearance
            </h2>
            <p className="muted t-body-sm">{theme === "dark" ? "Dark theme" : "Light theme"}, saved on this browser.</p>
          </div>
          <Button
            onClick={toggle}
            icon={theme === "dark" ? <Sun className="icon" aria-hidden="true" /> : <Moon className="icon" aria-hidden="true" />}
          >
            Use {theme === "dark" ? "light" : "dark"} theme
          </Button>
        </section>

        <section className="panel setting" aria-labelledby="tour-title">
          <div>
            <h2 id="tour-title" className="setting-title">
              Product tour
            </h2>
            <p className="muted t-body-sm">A short walkthrough of where everything is.</p>
          </div>
          <Button onClick={launchTour}>Start the tour</Button>
        </section>

        <section className="panel setting" aria-labelledby="sound-title">
          <div>
            <h2 id="sound-title" className="setting-title">
              Sound effects
            </h2>
            <p className="muted t-body-sm">Short tones for new messages, calls, results and errors. {sound.enabled ? "On" : "Off"}, saved on this browser.</p>
          </div>
          <Button
            onClick={sound.toggle}
            icon={sound.enabled ? <VolumeX className="icon" aria-hidden="true" /> : <Volume2 className="icon" aria-hidden="true" />}
          >
            Turn {sound.enabled ? "off" : "on"}
          </Button>
        </section>

        <section className="panel setting" aria-labelledby="signout-title">
          <div>
            <h2 id="signout-title" className="setting-title">
              Sign out
            </h2>
            <p className="muted t-body-sm">Your tickets and repositories stay as they are.</p>
          </div>
          <Button
            onClick={() => {
              setStoredToken("");
              queryClient.clear();
              navigate("/sign-in", { replace: true });
            }}
          >
            Sign out
          </Button>
        </section>
      </div>
    </>
  );
}

export function NotFoundPage() {
  return (
    <div className="notfound">
      <p className="mono muted">404</p>
      <h1 className="t-headline">This page does not exist</h1>
      <p className="muted measure">The link may be old, or the address mistyped.</p>
      <p>
        <Link to="/home">Go to My work</Link>
      </p>
    </div>
  );
}
