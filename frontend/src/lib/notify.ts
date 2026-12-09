import { toast } from "sonner";
import { playSound } from "./sound";

/** One call for a toast and its matching sound, so the two never drift apart. */
export const notify = {
  message(from: string, onRead: () => void) {
    playSound("receive");
    toast(`New message from ${from}`, { action: { label: "Read", onClick: onRead }, duration: 8000 });
  },
  info(message: string) {
    playSound("notify");
    toast(message);
  },
  success(message: string) {
    playSound("success");
    toast.success(message);
  },
  warning(message: string) {
    playSound("warning");
    toast.warning(message);
  },
  error(message: string) {
    playSound("error");
    toast.error(message);
  },
  complete(message: string) {
    playSound("complete");
    toast.success(message, { duration: 8000 });
  },
};
