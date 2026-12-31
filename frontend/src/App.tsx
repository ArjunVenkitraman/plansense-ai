import { Link, Route, Routes } from "react-router";
import "./App.css";
import { BarLayout } from "./Bar";
import { OnlySignedOut, RequireManager, RequireSignIn } from "./guards";
import { useSignedOut } from "./me";
import { AuthLayout } from "./pages/auth/AuthLayout";
import { CreateAccountPage } from "./pages/auth/CreateAccountPage";
import { ForgotPasswordPage } from "./pages/auth/ForgotPasswordPage";
import { JoinPage } from "./pages/auth/JoinPage";
import { ResetPasswordPage } from "./pages/auth/ResetPasswordPage";
import { SignInPage } from "./pages/auth/SignInPage";
import { NewProjectPage } from "./pages/NewProjectPage";
import { ProjectPage } from "./pages/ProjectPage";
import { ProjectsPage } from "./pages/ProjectsPage";
import { StatusPage } from "./pages/StatusPage";
import { TeamPage } from "./pages/TeamPage";

export function App() {
  useSignedOut();
  return (
    <Routes>
      <Route element={<AuthLayout />}>
        <Route element={<OnlySignedOut />}>
          <Route path="/sign-in" element={<SignInPage />} />
          <Route path="/create-account" element={<CreateAccountPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        </Route>
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="/join" element={<JoinPage />} />
      </Route>
      <Route element={<BarLayout />}>
        <Route element={<RequireSignIn />}>
          <Route path="/" element={<ProjectsPage />} />
          <Route path="/projects/:projectId" element={<ProjectPage />} />
          <Route path="/team" element={<TeamPage />} />
          <Route element={<RequireManager />}>
            <Route path="/new" element={<NewProjectPage />} />
          </Route>
        </Route>
        <Route path="/status" element={<StatusPage />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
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
