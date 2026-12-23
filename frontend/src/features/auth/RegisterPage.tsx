import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { FlaskConical, Lock, Mail, User } from "lucide-react";
import { useAuth } from "../../app/AuthContext";
import { Button, Card, Input, Select, useNotification } from "../../components/ui";
import { ApiError } from "../../lib/authApi";

export function RegisterPage() {
  const navigate = useNavigate();
  const { register } = useAuth();
  const { notify } = useNotification();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<"tester" | "developer" | "viewer">("tester");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (fullName.trim().length < 2) {
      setError("Enter your full name.");
      return;
    }
    if (!email.includes("@")) {
      setError("Enter a valid email address.");
      return;
    }
    if (password.length < 8) {
      setError("Password must be at least 8 characters with uppercase, lowercase, and a digit.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      const created = await register({
        full_name: fullName.trim(),
        email: email.trim(),
        password,
        role,
      });
      notify({
        tone: "pass",
        title: `Account created for ${created.email}`,
        description: "Sign in with your new credentials.",
      });
      navigate("/login");
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.message
          : "Unable to reach backend registration service. Ensure FastAPI and PostgreSQL are running.";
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
          <h1 className="text-lg font-semibold tracking-tight text-text">
            Create TestFlow account
          </h1>
          <p className="text-xs text-text-secondary">
            Register as a Tester, Developer, or read-only Viewer. Administrator roles are assigned
            by an existing admin.
          </p>
        </div>

        <Card className="bg-surface p-5">
          <form onSubmit={(e) => void handleSubmit(e)} className="space-y-3.5" noValidate>
            <Input
              id="reg-name"
              label="Full name"
              placeholder="Aarav Patel"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              leadingIcon={<User className="h-3.5 w-3.5" />}
            />

            <Input
              id="reg-email"
              label="Email address"
              type="email"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              leadingIcon={<Mail className="h-3.5 w-3.5" />}
            />

            <Select
              id="reg-role"
              label="Role"
              value={role}
              onChange={(e) => setRole(e.target.value as "tester" | "developer" | "viewer")}
              options={[
                { value: "tester", label: "Tester" },
                { value: "developer", label: "Developer" },
                { value: "viewer", label: "Viewer (Read-Only)" },
              ]}
            />

            <Input
              id="reg-password"
              label="Password"
              type="password"
              placeholder="8+ chars, upper, lower, digit"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              leadingIcon={<Lock className="h-3.5 w-3.5" />}
            />

            <Input
              id="reg-confirm"
              label="Confirm password"
              type="password"
              placeholder="Repeat password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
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
              {submitting ? "Creating account…" : "Create Account"}
            </Button>
          </form>

          <p className="mt-4 text-center text-xs text-text-secondary">
            Already registered?{" "}
            <Link to="/login" className="font-medium text-text hover:underline">
              Sign in
            </Link>
          </p>
        </Card>
      </div>
    </div>
  );
}
