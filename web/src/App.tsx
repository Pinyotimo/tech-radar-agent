import { MotionConfig } from "motion/react";
import { TooltipProvider } from "@/components/ui/tooltip";
import { HashRouter, Link, Navigate, Route, Routes } from "react-router-dom";
import { ThemeProvider } from "./lib/ThemeContext";
import { useArchive } from "./lib/data";
import Home from "./pages/Home";
import Day from "./pages/Day";
import Layout, { Loading } from "./components/Layout";
import { Card } from "./components/ui";

function Latest() {
  const { data, loading } = useArchive();
  if (loading) return <Layout><Loading /></Layout>;
  const last = data?.editions[data.editions.length - 1];
  return last ? <Navigate to={`/day/${last.date}`} replace /> : <Navigate to="/" replace />;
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
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/latest" element={<Latest />} />
          <Route path="/day/:date" element={<Day />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </HashRouter>
      </TooltipProvider>
      </MotionConfig>
    </ThemeProvider>
  );
}
