import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  Archive,
  ExternalLink,
  LogIn,
  MoreHorizontal,
  Pencil,
  Plus,
  Search,
  Trash2,
} from "lucide-react";
import { useAuth } from "../../app/AuthContext";
import {
  Badge,
  Button,
  ConfirmDialog,
  DataTable,
  Dropdown,
  EmptyState,
  ErrorState,
  Input,
  Modal,
  Pagination,
  Select,
  Textarea,
  useNotification,
  type TableColumn,
} from "../../components/ui";
import { workspaceApi, type ApiProject } from "../../lib/workspaceApi";

export function ProjectsPage() {
  const navigate = useNavigate();
  const { accessToken, isAuthenticated, isViewer } = useAuth();
  const { notify } = useNotification();

  const [projects, setProjects] = useState<ApiProject[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<ApiProject | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<ApiProject | null>(null);
  const [form, setForm] = useState({ name: "", key: "", base_url: "", description: "" });
  const pageSize = 10;

  const loadProjects = useCallback(async () => {
    if (!accessToken) return;
    setLoading(true);
    setError(null);
    try {
      const data = await workspaceApi.listProjects(accessToken, page, pageSize);
      setProjects(data.items);
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load projects.");
    } finally {
      setLoading(false);
    }
  }, [accessToken, page]);

  useEffect(() => {
    void loadProjects();
  }, [loadProjects]);

  const visibleProjects = projects.filter((p) => {
    if (statusFilter !== "all" && p.status !== statusFilter) return false;
    const q = query.trim().toLowerCase();
    if (!q) return true;
    return (
      p.name.toLowerCase().includes(q) ||
      p.key.toLowerCase().includes(q) ||
      p.base_url.toLowerCase().includes(q)
    );
  });

  function openCreate() {
    setEditing(null);
    setForm({ name: "", key: "", base_url: "https://", description: "" });
    setModalOpen(true);
  }

  function openEdit(project: ApiProject) {
    setEditing(project);
    setForm({
      name: project.name,
      key: project.key,
      base_url: project.base_url,
      description: project.description,
    });
    setModalOpen(true);
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!accessToken) return;
    try {
      if (editing) {
        await workspaceApi.updateProject(accessToken, editing.id, {
          name: form.name,
          base_url: form.base_url,
          description: form.description,
        });
        notify({ tone: "pass", title: `Updated ${editing.key}` });
      } else {
        const created = await workspaceApi.createProject(accessToken, form);
        notify({ tone: "pass", title: `Created project ${created.key}` });
      }
      setModalOpen(false);
      window.dispatchEvent(new Event("testflow:projects-changed"));
      await loadProjects();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Project save failed",
        description: err instanceof Error ? err.message : "Check form fields.",
      });
    }
  }

  async function handleArchive(project: ApiProject) {
    if (!accessToken) return;
    try {
      await workspaceApi.archiveProject(accessToken, project.id);
      notify({ tone: "warn", title: `Archived ${project.key}` });
      window.dispatchEvent(new Event("testflow:projects-changed"));
      await loadProjects();
    } catch (err) {
      notify({
        tone: "fail",
        title: "Archive failed",
        description: err instanceof Error ? err.message : "Insufficient permissions.",
      });
    }
  }

  if (!isAuthenticated) {
    return (
      <EmptyState
        title="Sign in to manage projects"
        description="Projects are stored in PostgreSQL and isolated by ownership and membership."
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

  const columns: TableColumn<ApiProject>[] = [
    {
      key: "name",
      header: "Project",
      render: (row) => (
        <Link to={`/projects/${row.id}`} className="block min-w-0 hover:underline">
          <div className="flex items-center gap-2">
            <span className="font-mono text-[11px] text-text-muted">{row.key}</span>
            <span className="truncate text-[13px] font-medium text-text">{row.name}</span>
          </div>
          <p className="mt-0.5 truncate text-[11.5px] text-text-muted">{row.base_url}</p>
        </Link>
      ),
    },
    {
      key: "status",
      header: "Status",
      className: "w-28",
      render: (row) => (
        <Badge
          tone={row.status === "active" ? "pass" : row.status === "paused" ? "warn" : "neutral"}
        >
          {row.status}
        </Badge>
      ),
    },
    {
      key: "updated",
      header: "Updated",
      className: "w-36",
      render: (row) => (
        <span className="font-mono text-xs tabular-nums text-text-secondary">
          {new Date(row.updated_at).toLocaleDateString()}
        </span>
      ),
    },
    {
      key: "actions",
      header: "",
      className: "w-12 text-right",
      render: (row) => (
        <Dropdown
          trigger={
            <button
              type="button"
              aria-label={`Actions for ${row.name}`}
              className="rounded-md p-1 text-text-secondary hover:bg-surface-active hover:text-text"
            >
              <MoreHorizontal className="h-4 w-4" />
            </button>
          }
          items={
            isViewer
              ? [
                  {
                    id: "open",
                    label: "View Details & Stats",
                    icon: <ExternalLink className="h-3.5 w-3.5" />,
                    onSelect: () => navigate(`/projects/${row.id}`),
                  },
                ]
              : [
                  {
                    id: "open",
                    label: "View Details & Stats",
                    icon: <ExternalLink className="h-3.5 w-3.5" />,
                    onSelect: () => navigate(`/projects/${row.id}`),
                  },
                  {
                    id: "edit",
                    label: "Edit Project",
                    icon: <Pencil className="h-3.5 w-3.5" />,
                    onSelect: () => openEdit(row),
                  },
                  {
                    id: "archive",
                    label: "Archive Project",
                    icon: <Archive className="h-3.5 w-3.5" />,
                    disabled: row.status === "archived",
                    onSelect: () => void handleArchive(row),
                  },
                  {
                    id: "delete",
                    label: "Delete Project",
                    danger: true,
                    icon: <Trash2 className="h-3.5 w-3.5" />,
                    onSelect: () => setDeleteTarget(row),
                  },
                ]
          }
        />
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-base font-semibold text-text">Projects</h1>
          <p className="text-xs text-text-secondary">
            Live database-backed software projects scoped to your account and memberships.
          </p>
        </div>
        {!isViewer && (
          <Button
            variant="primary"
            leftIcon={<Plus className="h-3.5 w-3.5" />}
            onClick={openCreate}
          >
            New Project
          </Button>
        )}
      </div>

      {error && <ErrorState message={error} onRetry={() => void loadProjects()} />}

      <div className="flex flex-col gap-2.5 sm:flex-row">
        <Input
          placeholder="Search name, key, or base URL…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          leadingIcon={<Search className="h-3.5 w-3.5" />}
          containerClassName="flex-1"
        />
        <Select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          containerClassName="w-full sm:w-40"
          options={[
            { value: "all", label: "All Statuses" },
            { value: "active", label: "Active" },
            { value: "paused", label: "Paused" },
            { value: "archived", label: "Archived" },
          ]}
        />
      </div>

      <DataTable
        columns={columns}
        rows={visibleProjects}
        rowKey={(r) => r.id}
        loading={loading}
        emptyTitle="No projects found"
        emptyDescription="Create your first project to organize test suites and automated test cases."
      />

      <Pagination page={page} pageSize={pageSize} totalItems={total} onPageChange={setPage} />

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? `Edit ${editing.key}` : "New Software Project"}
        footer={
          <>
            <Button variant="secondary" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" form="project-form" variant="primary">
              {editing ? "Save Changes" : "Create Project"}
            </Button>
          </>
        }
      >
        <form id="project-form" onSubmit={(e) => void handleSubmit(e)} className="space-y-3">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <Input
              label="Project name"
              required
              value={form.name}
              onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
              containerClassName="sm:col-span-2"
            />
            <Input
              label="Key"
              required
              disabled={Boolean(editing)}
              value={form.key}
              onChange={(e) => setForm((f) => ({ ...f, key: e.target.value }))}
            />
          </div>
          <Input
            label="Target Base URL"
            required
            placeholder="https://staging.example.com"
            value={form.base_url}
            onChange={(e) => setForm((f) => ({ ...f, base_url: e.target.value }))}
          />
          <Textarea
            label="Description"
            rows={3}
            value={form.description}
            onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))}
          />
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title={`Delete ${deleteTarget?.name ?? "project"}?`}
        description="Permanently deletes this project, its suites, and its test cases from the database."
        confirmLabel="Delete Project"
        onConfirm={() => {
          if (!deleteTarget || !accessToken) return;
          void workspaceApi
            .deleteProject(accessToken, deleteTarget.id)
            .then(() => {
              notify({ tone: "warn", title: `Deleted ${deleteTarget.key}` });
              return loadProjects();
            })
            .catch((err) =>
              notify({
                tone: "fail",
                title: "Delete failed",
                description: err instanceof Error ? err.message : "Unauthorized.",
              }),
            );
        }}
      />
    </div>
  );
}
