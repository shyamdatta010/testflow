import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { FlaskConical, Lock, Mail } from "lucide-react";
import { useAuth } from "../../app/AuthContext";
import { Button, Card, Input, useNotification } from "../../components/ui";
import { ApiError } from "../../lib/authApi";

export function LoginPage() {
  const navigate = useNavigate();
  const { login } = useAuth();
  const { notify } = useNotification();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (!email.includes("@")) {
      setError("Enter a valid email address.");
      return;
    }
    if (!password) {
      setError("Enter your password.");
      return;
    }
    setSubmitting(true);
    try {
      const signedIn = await login(email.trim(), password);
      notify({
        tone: "pass",
        title: `Welcome back, ${signedIn.full_name}`,
        description: `Signed in as ${signedIn.role}.`,
      });
      navigate("/");
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.message
          : "Unable to reach backend authentication service. Ensure FastAPI and PostgreSQL are running.";
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-bg px-4 py-10">
      <div className="w-full max-w-sm space-y-5">
        <div className="flex flex-col items-center gap-2 text-center">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg border border-border bg-surface">
            <FlaskConical className="h-5 w-5 text-status-warn" aria-hidden="true" />
          </div>
          <h1 className="text-lg font-semibold tracking-tight text-text">Sign in to TestFlow</h1>
          <p className="text-xs text-text-secondary">
            Automated Software Testing &amp; Quality Assurance Platform
          </p>
        </div>

        <Card className="bg-surface p-5">
          <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4" noValidate>
            <Input
              id="login-email"
              label="Email address"
              type="email"
              autoComplete="email"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              leadingIcon={<Mail className="h-3.5 w-3.5" />}
            />

            <Input
              id="login-password"
              label="Password"
              type="password"
              autoComplete="current-password"
              placeholder="Enter your password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              leadingIcon={<Lock className="h-3.5 w-3.5" />}
            />

            {error && (
              <p
                role="alert"
                className="rounded-md border border-status-fail/40 bg-status-fail/10 px-3 py-2 text-xs text-status-fail"
              >
                {error}
              </p>
            )}

            <Button type="submit" variant="primary" className="w-full" disabled={submitting}>
              {submitting ? "Signing in…" : "Sign In"}
            </Button>
          </form>

          <p className="mt-4 text-center text-xs text-text-secondary">
            Don&apos;t have an account?{" "}
            <Link to="/register" className="font-medium text-text hover:underline">
              Create account
            </Link>
          </p>
        </Card>

        <div className="text-center">
          <Link to="/" className="text-xs text-text-muted hover:text-text">
            ← Back to Dashboard
          </Link>
        </div>
      </div>
    </div>
  );
}
