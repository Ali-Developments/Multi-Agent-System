import { Toaster } from "sonner";
import { useTheme } from "../lib/theme";

/** Sonner, themed to match the app. Toast colors come from the design tokens in index.css. */
export function AppToaster() {
  const { theme } = useTheme();
  return <Toaster theme={theme} position="top-center" closeButton={false} offset={20} />;
}
