import { driver, type DriveStep } from "driver.js";
import "driver.js/dist/driver.css";
import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useMe } from "./auth";
import { playSound } from "./sound";

/**
 * First-run walkthroughs, built on driver.js (focus ring, popover, keyboard support).
 * Steps point at elements tagged data-tour="…". A step whose element is missing or hidden is skipped,
 * so the same tour works with the desktop sidebar, the mobile menu, and a closed task panel.
 */

export type TourName = "app" | "workspace";

const seenKey = (name: TourName, userId: string) => `devsim-tour:v1:${name}:${userId}`;

function seen(name: TourName, userId: string): boolean {
  try {
    return localStorage.getItem(seenKey(name, userId)) === "1";
  } catch {
    return true; // without storage, never nag
  }
}

function markSeen(name: TourName, userId: string) {
  try {
    localStorage.setItem(seenKey(name, userId), "1");
  } catch {
    /* ignore */
  }
}

const target = (id: string) => `[data-tour="${id}"]`;

function visible(selector: string): boolean {
  const el = document.querySelector<HTMLElement>(selector);
  return Boolean(el && el.getClientRects().length > 0);
}

const STEPS: Record<TourName, DriveStep[]> = {
  app: [
    {
      popover: {
        title: "Welcome to DevSim AI",
        description:
          "You work on real tickets and an AI team helps and reviews you. This 30-second tour shows where things are. Press Next, or Esc to skip.",
      },
    },
    {
      element: target("menu"),
      popover: { title: "Open the menu", description: "Tap here to open navigation: My work, Tickets, Performance and Profile.", side: "bottom" },
    },
    {
      element: target("nav"),
      popover: {
        title: "Your navigation",
        description: "My work shows what to do next. Tickets lists every task. Performance tracks your skills. Profile holds your settings.",
        side: "right",
      },
    },
    {
      element: target("nav-tickets"),
      popover: { title: "Start here: Tickets", description: "Click Tickets, pick one task and press Start ticket. Each one is a real task from an open-source project.", side: "right" },
    },
    {
      element: target("home-next"),
      popover: { title: "Your next step", description: "This area always tells you the one thing to do next, and takes you there with one click.", side: "top" },
    },
    {
      element: target("current-ticket"),
      popover: { title: "Your current ticket", description: "The ticket you are working on stays pinned here. Click it to jump back in from any page.", side: "right" },
    },
    {
      element: target("account"),
      popover: {
        title: "Account menu",
        description: "Switch between light and dark, turn sound effects on or off, replay this tour, or sign out.",
        side: "top",
      },
    },
  ],
  workspace: [
    {
      popover: {
        title: "Your ticket workspace",
        description: "Talk to your team, send your solution and read the reviews, all on this page. Here is how.",
      },
    },
    {
      element: target("roles"),
      popover: {
        title: "Four coworkers",
        description:
          "Client explains what is needed. Project manager assigns and plans. Senior engineer gives hints. QA tests your work. Click a name to switch. A dot means they wrote to you.",
        side: "bottom",
      },
    },
    {
      element: target("composer"),
      popover: {
        title: "Ask a question",
        description: "Type here and press Enter to send. Shift + Enter adds a new line. Start by asking the client what they need. You get hints, not answers.",
        side: "top",
      },
    },
    {
      element: target("voice"),
      popover: { title: "Prefer to talk?", description: "Start a voice call with any coworker. When QA or the senior wants to talk to you, the call rings here.", side: "bottom" },
    },
    {
      element: target("task-toggle"),
      popover: {
        title: "Task panel",
        description: "Open it to see what done means, your progress, and where to submit your solution. QA and review results show up there too.",
        side: "bottom",
      },
    },
    {
      element: target("submit"),
      popover: { title: "Send your solution", description: "When you are ready, paste your code and notes (or upload a PDF) and press Submit for review. QA tests it, asks you a few questions, then the senior reviews.", side: "left" },
    },
  ],
};

let active: ReturnType<typeof driver> | null = null;

export function startTour(name: TourName, userId?: string) {
  active?.destroy();
  const steps = STEPS[name].filter((step) => !step.element || visible(step.element as string));
  if (steps.length < 2) return;
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const tour = driver({
    steps,
    animate: !reduced,
    smoothScroll: !reduced,
    showProgress: true,
    progressText: "{{current}} of {{total}}",
    nextBtnText: "Next",
    prevBtnText: "Back",
    doneBtnText: "Got it",
    allowClose: true,
    overlayOpacity: 0.55,
    stagePadding: 6,
    stageRadius: 12,
    popoverClass: "tour-popover",
    onHighlighted: () => playSound("tap"),
    onDestroyed: () => {
      if (userId) markSeen(name, userId);
      active = null;
    },
  });
  active = tour;
  tour.drive();
}

/** Starts a tour the first time a learner reaches a screen. `ready` waits for the screen's content. */
export function useAutoTour(name: TourName, ready = true) {
  const me = useMe();
  const userId = me.data?.id;
  useEffect(() => {
    if (!ready || !userId || seen(name, userId)) return;
    const timer = window.setTimeout(() => startTour(name, userId), 900);
    return () => window.clearTimeout(timer);
  }, [name, ready, userId]);
}

/** Replays the tour for the screen you are on. From any other screen it goes to My work first. */
export function useTourLauncher() {
  const navigate = useNavigate();
  const userId = useMe().data?.id;
  return () => {
    if (/^\/tickets\/[^/]+\/setup/.test(window.location.pathname) && document.querySelector(target("composer"))) {
      startTour("workspace", userId);
      return;
    }
    navigate("/home");
    window.setTimeout(() => startTour("app", userId), 500);
  };
}
