import { Link, Route, Routes } from "react-router";
import "./App.css";
import { Logo } from "./icons";
import { NewProjectPage } from "./pages/NewProjectPage";
import { ProjectPage } from "./pages/ProjectPage";
import { ProjectsPage } from "./pages/ProjectsPage";
import { StatusPage } from "./pages/StatusPage";

export function App() {
  return (
    <>
      <header className="bar glass">
        <Link className="brand" to="/">
          <Logo />
          <span>PlanSense</span>
        </Link>
      </header>
      <Routes>
        <Route path="/" element={<ProjectsPage />} />
        <Route path="/new" element={<NewProjectPage />} />
        <Route path="/projects/:projectId" element={<ProjectPage />} />
        <Route path="/status" element={<StatusPage />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </>
  );
}

function NotFound() {
  return (
    <main>
      <div className="title">
        <h1>This page does not exist</h1>
      </div>
      <Link className="btn" to="/">
        Go to projects
      </Link>
    </main>
  );
}
