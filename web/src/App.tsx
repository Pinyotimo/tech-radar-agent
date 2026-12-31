import { MotionConfig } from "motion/react";
import { TooltipProvider } from "@/components/ui/tooltip";
import { Suspense, lazy, useEffect } from "react";
import { HashRouter, Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { ThemeProvider } from "./lib/ThemeContext";
import { useArchive } from "./lib/data";
import { LiveProvider } from "./lib/live";
import Home from "./pages/Home";
const Day = lazy(() => import("./pages/Day"));
const Stocks = lazy(() => import("./pages/Stocks"));
const Stock = lazy(() => import("./pages/Stock"));
const Week = lazy(() => import("./pages/Week"));
const Alerts = lazy(() => import("./pages/Alerts"));
const Economy = lazy(() => import("./pages/Economy"));
import Layout, { Loading } from "./components/Layout";
import { Card } from "./components/ui";

function Latest() {
  const { data, loading } = useArchive();
  if (loading) return <Layout><Loading /></Layout>;
  const last = data?.editions[data.editions.length - 1];
  return last ? <Navigate to={`/day/${last.date}`} replace /> : <Navigate to="/" replace />;
}

/** Start each new page at the top (a section change inside an edition keeps its own scroll rule). */
function ScrollToTop() {
  const { pathname, state } = useLocation();
  const toArchive = (state as { archive?: boolean } | null)?.archive;
  useEffect(() => {
    if (!toArchive) window.scrollTo({ top: 0 });
  }, [pathname, toArchive]);
  return null;
}

function NotFound() {
  return (
    <Layout>
      <Card className="mt-6">
        <h2 className="text-lg font-bold">That page is not here.</h2>
        <Link to="/" className="mt-2 inline-block font-semibold text-accent">Back to all editions</Link>
      </Card>
    </Layout>
  );
}

// Hash routes (#/day/2026-12-26) so every link works on GitHub Pages without server rewrites.
export default function App() {
  return (
    <ThemeProvider>
      <MotionConfig reducedMotion="user">
      <TooltipProvider delayDuration={200}>
      <HashRouter>
      <LiveProvider>
        <ScrollToTop />
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/latest" element={<Latest />} />
          <Route path="/day/:date" element={<Suspense fallback={<Layout><Loading /></Layout>}><Day /></Suspense>} />
          <Route path="/stocks" element={<Suspense fallback={<Layout><Loading what="counters" /></Layout>}><Stocks /></Suspense>} />
          <Route path="/stock/:sym" element={<Suspense fallback={<Layout><Loading what="counter" /></Layout>}><Stock /></Suspense>} />
          <Route path="/alerts" element={<Suspense fallback={<Layout><Loading what="alerts" /></Layout>}><Alerts /></Suspense>} />
          <Route path="/economy" element={<Suspense fallback={<Layout><Loading what="figures" /></Layout>}><Economy /></Suspense>} />
          <Route path="/week" element={<Suspense fallback={<Layout><Loading what="week" /></Layout>}><Week /></Suspense>} />
          <Route path="/week/:start" element={<Suspense fallback={<Layout><Loading what="week" /></Layout>}><Week /></Suspense>} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </LiveProvider>
      </HashRouter>
      </TooltipProvider>
      </MotionConfig>
    </ThemeProvider>
  );
}
