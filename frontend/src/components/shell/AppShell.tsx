import * as Dialog from "@radix-ui/react-dialog";
import { useEffect, useRef, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { useMediaQuery } from "../../lib/useMediaQuery";
import { SideNav } from "./SideNav";
import { TopBar } from "./TopBar";

const COLLAPSE_KEY = "devsim-sidebar-collapsed";

function storedCollapsed() {
  try {
    return localStorage.getItem(COLLAPSE_KEY) === "1";
  } catch {
    return false;
  }
}

export function AppShell() {
  const desktop = useMediaQuery("(min-width: 1024px)");
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(storedCollapsed);
  const menuButton = useRef<HTMLButtonElement>(null);
  const location = useLocation();

  useEffect(() => setDrawerOpen(false), [location.pathname]);
  useEffect(() => {
    if (desktop) setDrawerOpen(false);
  }, [desktop]);

  const toggleCollapsed = () =>
    setCollapsed((value) => {
      try {
        localStorage.setItem(COLLAPSE_KEY, value ? "0" : "1");
      } catch {
        /* the choice still applies for this visit */
      }
      return !value;
    });

  return (
    <div className="app" data-collapsed={desktop && collapsed}>
      <a className="skip-link" href="#content">
        Skip to content
      </a>

      {desktop ? (
        <aside className="sidenav" aria-label="Workspace">
          <SideNav collapsed={collapsed} onToggleCollapse={toggleCollapsed} onClose={() => undefined} />
        </aside>
      ) : (
        // Radix Dialog gives the drawer its focus trap, Escape to close, scroll lock and focus return.
        <Dialog.Root open={drawerOpen} onOpenChange={setDrawerOpen}>
          <Dialog.Portal>
            <Dialog.Overlay className="scrim" />
            <Dialog.Content className="sidenav" data-open="true" aria-describedby={undefined}>
              <Dialog.Title className="sr-only">Navigation</Dialog.Title>
              <SideNav drawer onClose={() => setDrawerOpen(false)} />
            </Dialog.Content>
          </Dialog.Portal>
        </Dialog.Root>
      )}

      <div className="main">
        <TopBar onOpenNav={() => setDrawerOpen(true)} menuButtonRef={menuButton} />
        <main id="content" className="page" tabIndex={-1}>
          <div className="page-inner">
            <div key={location.pathname} className="page-view">
              <Outlet />
            </div>
          </div>
        </main>
      </div>
    </div>
  );
}
