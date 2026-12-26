import { MotionConfig } from "motion/react";
import { lazy, StrictMode, Suspense } from "react";
import { createRoot } from "react-dom/client";
import { Gate } from "./app/Gate";
import { useIsHome } from "./app/route";
import "./index.css";

const Landing = lazy(() => import("./landing/Landing").then((module) => ({ default: module.Landing })));

function Root() {
  return <Suspense>{useIsHome() ? <Landing /> : <Gate />}</Suspense>;
}

// After a release, a tab that was already open asks for files that are gone. Loading it again gets the new ones.
const RELOADED_AT = "planwright-reloaded-at";
window.addEventListener("vite:preloadError", () => {
  if (Date.now() - Number(sessionStorage.getItem(RELOADED_AT)) < 60_000) return;
  sessionStorage.setItem(RELOADED_AT, String(Date.now()));
  window.location.reload();
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <MotionConfig reducedMotion="user">
      <Root />
    </MotionConfig>
  </StrictMode>,
);
