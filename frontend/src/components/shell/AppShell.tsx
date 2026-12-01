import { useCallback, useEffect, useRef, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { SideNav } from "./SideNav";
import { TopBar } from "./TopBar";

export function AppShell() {
  const [navOpen, setNavOpen] = useState(false);
  const menuButton = useRef<HTMLButtonElement>(null);
  const location = useLocation();

  const closeNav = useCallback(() => setNavOpen(false), []);

  // Return focus to the menu button after the drawer closes.
  const wasOpen = useRef(false);
  useEffect(() => {
    if (wasOpen.current && !navOpen) menuButton.current?.focus();
    wasOpen.current = navOpen;
  }, [navOpen]);

  useEffect(() => setNavOpen(false), [location.pathname]);
  useEffect(() => {
    const media = window.matchMedia("(min-width: 1024px)");
    const onChange = () => media.matches && setNavOpen(false);
    media.addEventListener("change", onChange);
    return () => media.removeEventListener("change", onChange);
  }, []);

  return (
    <div className="app">
      <a className="skip-link" href="#content">
        Skip to content
      </a>
      <SideNav open={navOpen} onClose={closeNav} />
      <div className="main" inert={navOpen}>
        <TopBar navOpen={navOpen} onToggleNav={() => setNavOpen((value) => !value)} menuButtonRef={menuButton} />
        <main id="content" className="page" tabIndex={-1}>
          <Outlet />
        </main>
      </div>
    </div>
  );
}
