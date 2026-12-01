import { Suspense, lazy, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  Routes,
  Route,
  Link,
  useParams,
} from "react-router-dom";
import "@fontsource-variable/geist";
import "./style.css";
import { Dashboard, Header } from "./Desk";
import { Create, Review } from "./Input";
import { getProject, fromRecord, message } from "./services/api";
const Workspace = lazy(() =>
  import("./Workspace").then((m) => ({ default: m.Workspace })),
);
import { useDesk } from "./store";
function Missing() {
  return (
    <>
      <Header />
      <main className="desk">
        <h1>Page unavailable</h1>
        <Link to="/">Return to project desk</Link>
      </main>
    </>
  );
}
function ProjectRoute() {
  const { id, module } = useParams();
  const p = useDesk((s) => s.projects.find((x) => x.id === id));
  const [error, setError] = useState("");
  useEffect(() => {
    let current = true;
    setError("");
    if (id && !p)
      getProject(id)
        .then((record) => {
          if (current) useDesk.getState().upsert(fromRecord(record));
        })
        .catch((e) => {
          if (current) setError(message(e));
        });
    return () => {
      current = false;
    };
  }, [id, !!p]);
  return p ? (
    module === "review" ? (
      <Review key={id} p={p} />
    ) : (
      <Suspense
        fallback={
          <main className="desk" role="status">
            Opening workspace…
          </main>
        }
      >
        <Workspace key={id} p={p} />
      </Suspense>
    )
  ) : (
    <>
      <Header />
      <main className="desk">
        <p role="status">{error || "Opening project…"}</p>
        <Link to="/">Return to project desk</Link>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  <BrowserRouter>
    <Routes>
      <Route path="/" element={<Dashboard />} />
      <Route path="/examples" element={<Dashboard library />} />
      <Route path="/new" element={<Create />} />
      <Route path="/project/:id/:module?" element={<ProjectRoute />} />
      <Route path="*" element={<Missing />} />
    </Routes>
  </BrowserRouter>,
);
