import { useEffect, useState } from "react";
import { Download, Share, WifiOff } from "lucide-react";

/** Installable app: service worker registration, the browser's install prompt and an offline notice. */
interface InstallEvent extends Event { prompt: () => Promise<void>; userChoice: Promise<{ outcome: string }> }

let deferred: InstallEvent | null = null;
const subs = new Set<() => void>();
const ping = () => subs.forEach((f) => f());

export function registerSW() {
  if (!import.meta.env.PROD || !("serviceWorker" in navigator)) return;
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    deferred = e as InstallEvent;
    ping();
  });
  window.addEventListener("appinstalled", () => { deferred = null; ping(); });
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("sw.js", { scope: "./" }).catch(() => {});
  });
}

/** Ask the service worker to keep the newest edition and the day page code, so it opens offline. */
export function saveForOffline(date?: string) {
  if (!date || !("serviceWorker" in navigator) || !navigator.serviceWorker.controller) return;
  const run = () => {
    fetch(`data/days/${date}.json`).catch(() => {});
    import("../pages/Day").catch(() => {});
  };
  ("requestIdleCallback" in window ? (window as Window & { requestIdleCallback: (f: () => void) => void }).requestIdleCallback : setTimeout)(run);
}

const standalone = () => window.matchMedia?.("(display-mode: standalone)").matches || (navigator as Navigator & { standalone?: boolean }).standalone === true;
const isIOS = () => /iphone|ipad|ipod/i.test(navigator.userAgent) && !/crios|fxios/i.test(navigator.userAgent);

export function useInstall() {
  const [, set] = useState(0);
  useEffect(() => {
    const f = () => set((n) => n + 1);
    subs.add(f);
    return () => void subs.delete(f);
  }, []);
  return {
    installed: standalone(),
    canPrompt: !!deferred,
    iosHint: !standalone() && !deferred && isIOS(),
    install: async () => {
      if (!deferred) return;
      await deferred.prompt();
      await deferred.userChoice.catch(() => undefined);
      deferred = null;
      ping();
    },
  };
}

/** "Install app" button, or the iPhone steps, or nothing once installed. */
export function InstallButton({ className = "" }: { className?: string }) {
  const { installed, canPrompt, iosHint, install } = useInstall();
  if (installed) return null;
  if (canPrompt)
    return (
      <button type="button" onClick={install} className={className}>
        <Download className="size-4" />Install the app
      </button>
    );
  if (iosHint)
    return <p className={`${className} text-xs text-muted`}><Share className="size-4" />On iPhone: tap Share, then Add to Home Screen.</p>;
  return null;
}

export function useOnline() {
  const [on, setOn] = useState(typeof navigator === "undefined" ? true : navigator.onLine);
  useEffect(() => {
    const up = () => setOn(true);
    const down = () => setOn(false);
    window.addEventListener("online", up);
    window.addEventListener("offline", down);
    return () => {
      window.removeEventListener("online", up);
      window.removeEventListener("offline", down);
    };
  }, []);
  return on;
}

export function OfflineBar() {
  const on = useOnline();
  if (on) return null;
  return (
    <div className="flex items-center justify-center gap-2 bg-amber-500/15 px-4 py-1.5 text-xs font-semibold text-amber-700 dark:text-amber-300" role="status">
      <WifiOff className="size-3.5" />You're offline. Showing the editions saved on this device; live prices return when you reconnect.
    </div>
  );
}
