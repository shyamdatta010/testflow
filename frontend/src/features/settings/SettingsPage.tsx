import { useEffect, useState, type FormEvent } from "react";
import { KeyRound, RefreshCw, Save, ShieldCheck, UserCheck } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../app/AuthContext";
import { Badge, Button, Card, Input, useNotification } from "../../components/ui";
import { changeUserPassword } from "../../lib/authApi";
import type { SystemHealthSnapshot } from "../../types/health";

export function SettingsPage({
  health,
  onRefreshHealth,
}: {
  health: SystemHealthSnapshot;
  onRefreshHealth: () => void;
}) {
  const { user, accessToken, isAuthenticated, updateProfile, logout } = useAuth();
  const { notify } = useNotification();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [savingProfile, setSavingProfile] = useState(false);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [savingPassword, setSavingPassword] = useState(false);

  useEffect(() => {
    setFullName(user?.full_name ?? "");
  }, [user?.full_name]);

  const apiUp = health.live?.status === "ok";
  const dbUp = health.ready?.database.status === "up";
  const aiUp = health.ready?.ai_provider.status === "up";

  async function handleProfileSave(e: FormEvent) {
    e.preventDefault();
    const trimmed = fullName.trim();
    if (trimmed.length < 2) {
      notify({ tone: "fail", title: "Name must be at least 2 characters." });
      return;
    }
    setSavingProfile(true);
    try {
      await updateProfile(trimmed);
      notify({ tone: "pass", title: "Profile updated" });
    } catch (err) {
      notify({
        tone: "fail",
        title: "Profile update failed",
        description: err instanceof Error ? err.message : "Unable to save profile.",
      });
    } finally {
      setSavingProfile(false);
    }
  }

  async function handlePasswordSave(e: FormEvent) {
    e.preventDefault();
    if (!accessToken) return;
    if (newPassword.length < 8) {
      notify({ tone: "fail", title: "New password must be at least 8 characters." });
      return;
    }
    if (newPassword !== confirmPassword) {
      notify({ tone: "fail", title: "New passwords do not match." });
      return;
    }
    setSavingPassword(true);
    try {
      await changeUserPassword(accessToken, {
        current_password: currentPassword,
        new_password: newPassword,
      });
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      notify({
        tone: "pass",
        title: "Password updated — please sign in again",
        description: "All prior refresh sessions were revoked.",
      });
      await logout();
      navigate("/login");
    } catch (err) {
      notify({
        tone: "fail",
        title: "Password update failed",
        description: err instanceof Error ? err.message : "Check current password.",
      });
    } finally {
      setSavingPassword(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-text">Settings</h1>
          <p className="text-xs text-text-secondary">
            Account profile, password security, and live backend readiness probes.
          </p>
        </div>
        <Button
          variant="secondary"
          leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
          onClick={onRefreshHealth}
        >
          Refresh Probes
        </Button>
      </div>

      {isAuthenticated && user && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <Card className="p-4">
            <div className="mb-3 flex items-center gap-2 text-xs font-medium text-text">
              <UserCheck className="h-4 w-4 text-text-secondary" />
              Profile Details
            </div>
            <form onSubmit={(e) => void handleProfileSave(e)} className="space-y-3">
              <Input
                label="Full Name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                required
                minLength={2}
              />
              <Input
                label="Email Address"
                value={user.email}
                readOnly
                className="text-text-muted"
              />
              <Input label="Role" value={user.role} readOnly className="text-text-muted" />
              <Button
                type="submit"
                variant="primary"
                size="sm"
                disabled={savingProfile}
                leftIcon={<Save className="h-3.5 w-3.5" />}
              >
                Save Profile
              </Button>
            </form>
          </Card>

          <Card className="p-4">
            <div className="mb-3 flex items-center gap-2 text-xs font-medium text-text">
              <KeyRound className="h-4 w-4 text-text-secondary" />
              Change Password
            </div>
            <form onSubmit={(e) => void handlePasswordSave(e)} className="space-y-3">
              <Input
                label="Current Password"
                type="password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                required
                autoComplete="current-password"
              />
              <Input
                label="New Password"
                type="password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                required
                minLength={8}
                autoComplete="new-password"
              />
              <Input
                label="Confirm New Password"
                type="password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                required
                minLength={8}
                autoComplete="new-password"
              />
              <Button
                type="submit"
                variant="secondary"
                size="sm"
                disabled={savingPassword}
                leftIcon={<KeyRound className="h-3.5 w-3.5" />}
              >
                Update Password
              </Button>
            </form>
          </Card>
        </div>
      )}

      {/* Live Environment Readiness (Real Backend Calls) */}
      <Card className="overflow-hidden">
        <div className="border-b border-border bg-surface px-4 py-2.5">
          <h2 className="text-xs font-medium text-text">Live Environment Status (Real API)</h2>
        </div>
        <div className="divide-y divide-border text-xs">
          <div className="flex items-center justify-between px-4 py-3">
            <div>
              <p className="font-medium text-text">FastAPI Backend (/api/v1/health/live)</p>
              <p className="text-[11px] text-text-muted">
                {apiUp
                  ? `${health.live?.service} v${health.live?.version}`
                  : (health.error ?? "Offline")}
              </p>
            </div>
            <Badge tone={apiUp ? "pass" : "fail"}>{apiUp ? "Online" : "Offline"}</Badge>
          </div>
          <div className="flex items-center justify-between px-4 py-3">
            <div>
              <p className="font-medium text-text">Database (/api/v1/health/ready)</p>
              <p className="font-mono text-[11px] text-text-muted">
                {health.ready?.database.detail ?? "Pending probe"}
              </p>
            </div>
            <Badge tone={dbUp ? "pass" : "fail"}>{dbUp ? "Connected" : "Unavailable"}</Badge>
          </div>
          <div className="flex items-center justify-between px-4 py-3">
            <div>
              <p className="font-medium text-text">Gemini API Key (Backend .env)</p>
              <p className="font-mono text-[11px] text-text-muted">
                {health.ready?.ai_provider.detail ?? "Pending probe"}
              </p>
            </div>
            <Badge tone={aiUp ? "pass" : "warn"}>{aiUp ? "Configured" : "Not Set"}</Badge>
          </div>
        </div>
      </Card>

      <Card className="space-y-4 p-4">
        <div className="flex items-center gap-2 text-xs font-medium text-text">
          <ShieldCheck className="h-4 w-4 text-status-pass" />
          Execution &amp; Security Policy (Default Safeguards)
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <Input label="API Base URL" value="/api/v1" readOnly className="font-mono" />
          <Input label="Default Max Step Timeout (s)" value="30" readOnly className="font-mono" />
          <Input label="Default Max Run Timeout (s)" value="120" readOnly className="font-mono" />
          <Input label="Secrets Storage" value="Backend .env only (never bundled)" readOnly />
        </div>
      </Card>
    </div>
  );
}
