import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { Archive, ArrowLeft, Globe, LogIn, UserPlus } from "lucide-react";
import { Archive, ArrowLeft, GitBranch, Globe, LogIn, UserPlus } from "lucide-react";
import { useAuth } from "../../app/AuthContext";
import {
  Badge,
  Button,
  Card,
  DataTable,
  EmptyState,
  ErrorState,
  Input,
  KpiCard,
  LoadingState,
  Modal,
  Select,
  useNotification,
  type TableColumn,
} from "../../components/ui";
import {
  workspaceApi,
  type ApiProject,
  type ApiProjectActivity,
  type ApiProjectMember,
  type ApiProjectStats,
} from "../../lib/workspaceApi";

export function ProjectDetailsPage() {
  const { projectId } = useParams();
  const { accessToken, isAuthenticated } = useAuth();
  const { notify } = useNotification();

  const [project, setProject] = useState<ApiProject | null>(null);
  const [stats, setStats] = useState<ApiProjectStats | null>(null);
  const [members, setMembers] = useState<ApiProjectMember[]>([]);
  const [activity, setActivity] = useState<ApiProjectActivity[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [inviteOpen, setInviteOpen] = useState(false);
  const [memberForm, setMemberForm] = useState<{
    user_id: string;
    project_role: "admin" | "tester" | "developer";
  }>({ user_id: "", project_role: "tester" });

  const loadAll = useCallback(async () => {
    if (!accessToken || !projectId) return;
    setLoading(true);
    setError(null);
    try {
      const [proj, st, mem, act] = await Promise.all([
        workspaceApi.getProject(accessToken, projectId),
        workspaceApi.getProjectStats(accessToken, projectId),
        workspaceApi.listMembers(accessToken, projectId),
        workspaceApi.getProjectActivity(accessToken, projectId),
      ]);
      setProject(proj);
      setStats(st);
      setMembers(mem);
      setActivity(act);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load project details.");
    } finally {
      setLoading(false);
    }
  }, [accessToken, projectId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function handleAddMember(e: FormEvent) {
    e.preventDefault();
    if (!accessToken || !projectId || !memberForm.user_id.trim()) return;
    try {
      await workspaceApi.addMember(accessToken, projectId, {
        user_id: memberForm.user_id.trim(),
        project_role: memberForm.project_role,
      });
      setInviteOpen(false);
      setMemberForm({ user_id: "", project_role: "tester" });
      notify({ tone: "pass", title: "Project member assigned" });
      await loadAll();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Could not assign member",
        description: err instanceof Error ? err.message : "Verify user UUID.",
      });
    }
  }

  if (!isAuthenticated) {
    return (
      <EmptyState
        title="Sign in to view project details"
        description="Project statistics, members, and activity logs require authentication."
        action={
          <Link to="/login">
            <Button variant="primary" leftIcon={<LogIn className="h-3.5 w-3.5" />}>
              Sign In
            </Button>
          </Link>
        }
      />
    );
  }

  if (loading && !project) return <LoadingState label="Loading project details…" />;
  if (error) return <ErrorState message={error} onRetry={() => void loadAll()} />;
  if (!project)
    return (
      <EmptyState
        title="Project not found"
        description="Select a project from the Projects directory."
      />
    );

  const memberColumns: TableColumn<ApiProjectMember>[] = [
    {
      key: "member",
      header: "Member",
      render: (m) => (
        <div>
          <p className="text-[13px] font-medium text-text">{m.full_name ?? m.user_id}</p>
          <p className="text-[11.5px] text-text-muted">{m.email ?? m.user_id}</p>
        </div>
      ),
    },
    {
      key: "role",
      header: "Role",
      render: (m) => <Badge tone="neutral">{m.project_role}</Badge>,
    },
    {
      key: "joined",
      header: "Joined",
      render: (m) => (
        <span className="font-mono text-xs text-text-secondary">
          {new Date(m.joined_at).toLocaleDateString()}
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <Link
            to="/projects"
            className="inline-flex items-center gap-1 text-xs text-text-muted hover:text-text"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Projects
          </Link>
          <div className="flex items-center gap-2">
            <h1 className="text-base font-semibold text-text">{project.name}</h1>
            <Badge tone="neutral">{project.key}</Badge>
            <Badge
              tone={
                project.status === "active"
                  ? "pass"
                  : project.status === "paused"
                    ? "warn"
                    : "neutral"
              }
            >
              {project.status}
            </Badge>
          </div>
          <p className="text-xs text-text-secondary">{project.description}</p>
        </div>

        <div className="flex items-center gap-2">
          <Link to={`/requirements?project_id=${project.id}`}>
            <Button variant="secondary" leftIcon={<GitBranch className="h-3.5 w-3.5" />}>
              Requirements & RTM
            </Button>
          </Link>
          <Button
            variant="secondary"
            leftIcon={<UserPlus className="h-3.5 w-3.5" />}
            onClick={() => setInviteOpen(true)}
          >
            Assign Member
          </Button>
          {project.status !== "archived" && (
            <Button
              variant="danger"
              leftIcon={<Archive className="h-3.5 w-3.5" />}
              onClick={() => {
                if (!accessToken) return;
                void workspaceApi.archiveProject(accessToken, project.id).then(() => {
                  notify({ tone: "warn", title: `Archived ${project.key}` });
                  return loadAll();
                });
              }}
            >
              Archive
            </Button>
          )}
        </div>
      </div>

      <section className="grid grid-cols-1 gap-3 md:grid-cols-3">
      <section className="grid grid-cols-1 gap-3 md:grid-cols-4">
        <KpiCard
          value={stats?.total_cases ?? 0}
          label={`Test Cases (${stats?.automated_cases ?? 0} Auto / ${stats?.manual_cases ?? 0} Manual)`}
          tone="pass"
        />
        <KpiCard
          value={`${stats?.pass_rate ?? 0}%`}
          label={`Pass Rate (${stats?.total_runs ?? 0} Runs · ${stats?.total_suites ?? 0} Suites)`}
          tone="warn"
        />
        <KpiCard
          value={
            stats?.requirement_verification_pct !== null &&
            stats?.requirement_verification_pct !== undefined
              ? `${stats.requirement_verification_pct}%`
              : "N/A"
          }
          label={`Requirements Verified (${stats?.verified_requirements ?? 0}/${stats?.total_requirements ?? 0})`}
          tone="pass"
        />
        <KpiCard
          value={stats?.open_defects ?? 0}
          label={`Open Defects (${stats?.member_count ?? 0} Members)`}
          tone="fail"
        />
      </section>

      <Card className="flex flex-wrap items-center justify-between gap-2 p-4">
        <div className="flex items-center gap-2 text-xs text-text-secondary">
          <Globe className="h-4 w-4 text-text-muted" />
          <span>Target Base URL</span>
        </div>
        <code className="rounded border border-border bg-surface px-2.5 py-1 font-mono text-xs text-text">
          {project.base_url}
        </code>
      </Card>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="space-y-2">
          <h2 className="text-xs font-medium text-text-secondary">Assigned Members</h2>
          <DataTable
            columns={memberColumns}
            rows={members}
            rowKey={(m) => `${m.project_id}-${m.user_id}`}
          />
        </div>

        <div className="space-y-2">
          <h2 className="text-xs font-medium text-text-secondary">Recent Activity</h2>
          <Card className="divide-y divide-border">
            {activity.length === 0 ? (
              <p className="p-4 text-xs text-text-muted">No recorded activity yet.</p>
            ) : (
              activity.map((item) => (
                <div key={item.id} className="space-y-1 px-4 py-3">
                  <div className="flex items-center justify-between gap-2">
                    <Badge tone="neutral">{item.action}</Badge>
                    <span className="font-mono text-[11px] tabular-nums text-text-muted">
                      {new Date(item.created_at).toLocaleString()}
                    </span>
                  </div>
                  <p className="text-xs text-text-secondary">
                    {item.actor_name ?? "System"} · {item.entity_type}
                  </p>
                </div>
              ))
            )}
          </Card>
        </div>
      </div>

      <Modal
        open={inviteOpen}
        onClose={() => setInviteOpen(false)}
        title="Assign Project Member"
        footer={
          <>
            <Button variant="secondary" onClick={() => setInviteOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" form="assign-member-form" variant="primary">
              Assign
            </Button>
          </>
        }
      >
        <form
          id="assign-member-form"
          onSubmit={(e) => void handleAddMember(e)}
          className="space-y-3"
        >
          <Input
            label="User UUID"
            required
            placeholder="Paste registered user UUID"
            value={memberForm.user_id}
            onChange={(e) => setMemberForm((f) => ({ ...f, user_id: e.target.value }))}
            className="font-mono"
          />
          <Select
            label="Project Role"
            value={memberForm.project_role}
            onChange={(e) =>
              setMemberForm((f) => ({
                ...f,
                project_role: e.target.value as "admin" | "tester" | "developer",
              }))
            }
            options={[
              { value: "tester", label: "Tester" },
              { value: "developer", label: "Developer" },
              { value: "admin", label: "Administrator" },
            ]}
          />
        </form>
      </Modal>
    </div>
  );
}
