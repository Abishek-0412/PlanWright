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

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <MotionConfig reducedMotion="user">
      <Root />
    </MotionConfig>
  </StrictMode>,
);
