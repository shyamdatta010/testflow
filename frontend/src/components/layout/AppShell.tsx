import { useEffect, useState, type ReactNode } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  BookOpen,
  Bug,
  CalendarClock,
  ChevronRight,
  ChevronsUpDown,
  FileBarChart2,
  FlaskConical,
  FolderKanban,
  GitBranch,
  Home,
  Layers,
  ListChecks,
  LogIn,
  LogOut,
  MoreHorizontal,
  PanelLeft,
  PlayCircle,
  Plus,
  RefreshCw,
  Search,
  Send,
  Settings,
  Sparkles,
  Star,
  User,
  UserPlus,
  Workflow,
} from "lucide-react";
import { useAuth } from "../../app/AuthContext";
import { workspaceApi, type ApiProject } from "../../lib/workspaceApi";
import { Button, Dropdown, Input, Modal, Tooltip, cn } from "../ui";

const SIDEBAR_NAV = [
  { to: "/", label: "Dashboard", icon: Home, end: true },
  { to: "/projects", label: "Projects", icon: FolderKanban },
  { to: "/requirements", label: "Requirements", icon: GitBranch },
  { to: "/schedules", label: "Schedules", icon: CalendarClock },
  { to: "/reports", label: "Reports", icon: FileBarChart2 },
  { to: "/analytics", label: "Analytics", icon: BarChart3 },
  { to: "/activity-logs", label: "Activity Logs", icon: Activity },
  { to: "/settings", label: "Settings", icon: Settings },
] as const;

const TOPBAR_TABS = [
  { to: "/", label: "Overview", end: true },
  { to: "/requirements", label: "RTM" },
  { to: "/test-suites", label: "Suites" },
  { to: "/test-cases", label: "Tests" },
  { to: "/test-execution", label: "Runs" },
  { to: "/api-testing", label: "API" },
  { to: "/web-automation", label: "Web" },
  { to: "/bug-tracker", label: "Bugs" },
] as const;

const ROUTE_TITLES: Record<string, { section: string; title: string }> = {
  "/": { section: "Dashboard", title: "Overview" },
  "/projects": { section: "Workspace", title: "Projects" },
  "/requirements": { section: "Quality", title: "Requirements & RTM" },
  "/test-suites": { section: "Testing", title: "Test Suites" },
  "/test-cases": { section: "Testing", title: "Test Cases" },
  "/test-execution": { section: "Automation", title: "Test Execution" },
  "/schedules": { section: "Automation", title: "Scheduled Tests" },
  "/api-testing": { section: "Automation", title: "API Testing" },
  "/web-automation": { section: "Automation", title: "Web Automation" },
  "/bug-tracker": { section: "Quality", title: "Bug Tracker" },
  "/ai-generator": { section: "AI Assistant", title: "AI Test Generator" },
  "/reports": { section: "Insights", title: "Reports" },
  "/analytics": { section: "Insights", title: "Analytics" },
  "/activity-logs": { section: "Audit", title: "Activity Logs" },
  "/settings": { section: "Workspace", title: "Settings" },
};

const QUICK_LINKS = [
  { to: "/", label: "Dashboard", icon: Home },
  { to: "/projects", label: "Projects", icon: FolderKanban },
  { to: "/requirements", label: "Requirements & RTM", icon: GitBranch },
  { to: "/test-suites", label: "Test Suites", icon: Layers },
  { to: "/test-cases", label: "Test Cases", icon: ListChecks },
  { to: "/test-execution", label: "Test Execution", icon: PlayCircle },
  { to: "/schedules", label: "Scheduled Tests", icon: CalendarClock },
  { to: "/api-testing", label: "API Testing", icon: Send },
  { to: "/web-automation", label: "Web Automation", icon: Workflow },
  { to: "/bug-tracker", label: "Bug Tracker", icon: Bug },
  { to: "/ai-generator", label: "AI Test Generator", icon: Sparkles },
  { to: "/reports", label: "Reports", icon: FileBarChart2 },
  { to: "/analytics", label: "Analytics", icon: BarChart3 },
  { to: "/activity-logs", label: "Activity Logs", icon: Activity },
  { to: "/settings", label: "Settings", icon: Settings },
  { to: "/login", label: "Login", icon: LogIn },
  { to: "/register", label: "Registration", icon: UserPlus },
];

export interface AppShellProps {
  onRefreshHealth?: () => void;
  children: ReactNode;
}

export function AppShell({ onRefreshHealth, children }: AppShellProps) {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, accessToken, isAuthenticated, isViewer, logout } = useAuth();
  const [recentProjects, setRecentProjects] = useState<ApiProject[]>([]);
  useEffect(() => {
    if (!accessToken) {
      setRecentProjects([]);
      return;
    }
    const fetchRecent = () => {
      void workspaceApi
        .listProjects(accessToken, 1, 4)
        .then((r) => setRecentProjects(r.items))
        .catch(() => undefined);
    };
    fetchRecent();
    window.addEventListener("testflow:projects-changed", fetchRecent);
    return () => window.removeEventListener("testflow:projects-changed", fetchRecent);
  }, [accessToken]);
  const [sidebarOpen, setSidebarOpen] = useState(() =>
    typeof window === "undefined" ? true : window.innerWidth >= 768,
  );
  const [searchOpen, setSearchOpen] = useState(false);
  const [quickQuery, setQuickQuery] = useState("");

  const meta =
    ROUTE_TITLES[location.pathname] ??
    (location.pathname.startsWith("/projects/")
      ? { section: "Projects", title: "Project Details" }
      : { section: "TestFlow", title: "Workspace" });

  const visibleTopbarTabs = isViewer
    ? TOPBAR_TABS.filter((tab) => tab.to !== "/api-testing" && tab.to !== "/web-automation")
    : TOPBAR_TABS;

  const filteredLinks = QUICK_LINKS.filter((item) => {
    if (
      isViewer &&
      (item.to === "/api-testing" || item.to === "/web-automation" || item.to === "/ai-generator")
    ) {
      return false;
    }
    return item.label.toLowerCase().includes(quickQuery.trim().toLowerCase());
  });

  return (
    <div className="flex h-full min-h-screen bg-bg text-text">
      {sidebarOpen && (
        <aside className="flex w-[var(--sidebar-width)] shrink-0 flex-col border-r border-border bg-surface">
          <div className="flex items-center gap-2 px-4 pt-3.5 pb-3">
            <FlaskConical className="h-[18px] w-[18px] text-status-warn" aria-hidden="true" />
            <NavLink to="/" className="text-[15px] font-semibold tracking-tight text-text">
              TestFlow
            </NavLink>
          </div>

          {!isViewer ? (
            <div className="px-3 pb-3">
              <Button
                variant="secondary"
                className="w-full justify-center"
                leftIcon={
                  <Sparkles className="h-3.5 w-3.5 text-text-secondary" aria-hidden="true" />
                }
                onClick={() => navigate("/ai-generator")}
              >
                New AI Session
              </Button>
            </div>
          ) : (
            <div className="px-3 pb-3">
              <div className="flex h-8 items-center justify-center rounded-md border border-border bg-bg text-[11px] font-medium text-text-secondary">
                Read-Only Viewer Mode
              </div>
            </div>
          )}

          <nav className="flex-1 space-y-4 overflow-y-auto px-3 py-1" aria-label="Primary">
            <ul className="space-y-0.5">
              <li>
                <button
                  type="button"
                  onClick={() => setSearchOpen(true)}
                  className="flex h-8 w-full items-center gap-2.5 rounded-md px-2.5 text-[13px] text-text-secondary transition-colors hover:bg-surface-active/55 hover:text-text"
                >
                  <Search className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>Search</span>
                </button>
              </li>

              {SIDEBAR_NAV.map(({ to, label, icon: Icon, ...rest }) => (
                <li key={to}>
                  <NavLink
                    to={to}
                    end={"end" in rest ? rest.end : false}
                    className={({ isActive }) =>
                      cn(
                        "flex h-8 w-full items-center gap-2.5 rounded-md px-2.5 text-[13px] transition-colors",
                        isActive
                          ? "bg-surface-active font-medium text-text"
                          : "text-text-secondary hover:bg-surface-active/55 hover:text-text",
                      )
                    }
                  >
                    <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>{label}</span>
                  </NavLink>
                </li>
              ))}
            </ul>

            <div>
              <p className="px-2.5 pb-1 text-[11px] font-medium text-text-muted">Recent Projects</p>
              <ul className="space-y-0.5">
                {recentProjects.length === 0 ? (
                  <li className="px-2.5 py-1 text-[11px] text-text-muted">
                    {isAuthenticated ? "No projects yet" : "Sign in to list projects"}
                  </li>
                ) : (
                  recentProjects.map((proj) => (
                    <li key={proj.id}>
                      <NavLink
                        to={`/projects/${proj.id}`}
                        className={({ isActive }) =>
                          cn(
                            "flex h-7 w-full items-center gap-2 rounded-md px-2.5 text-xs transition-colors",
                            isActive
                              ? "bg-surface-active font-medium text-text"
                              : "text-text-secondary hover:bg-surface-active/45 hover:text-text",
                          )
                        }
                      >
                        <BookOpen
                          className="h-3.5 w-3.5 shrink-0 text-text-muted"
                          aria-hidden="true"
                        />
                        <span className="truncate">{proj.name}</span>
                      </NavLink>
                    </li>
                  ))
                )}
              </ul>
              <NavLink
                to="/projects"
                className="mt-1 flex items-center justify-between rounded-md px-2.5 py-1 text-xs text-text-secondary hover:bg-surface-active/45 hover:text-text"
              >
                <span>View All</span>
                <ChevronRight className="h-3.5 w-3.5 text-text-muted" aria-hidden="true" />
              </NavLink>
            </div>

            {!isViewer && (
              <div>
                <p className="px-2.5 pb-1 text-[11px] font-medium text-text-muted">AI Assistant</p>
                <NavLink
                  to="/ai-generator"
                  className="flex h-7 w-full items-center justify-between rounded-md px-2.5 text-xs text-text-secondary transition-colors hover:bg-surface-active/45 hover:text-text"
                >
                  <span>Open AI Generator</span>
                  <ChevronRight className="h-3.5 w-3.5 text-text-muted" aria-hidden="true" />
                </NavLink>
              </div>
            )}
          </nav>

          <div className="border-t border-border p-2.5">
            <Dropdown
              align="left"
              trigger={
                <div className="flex w-[219px] items-center justify-between rounded-md px-2 py-1.5 transition-colors hover:bg-surface-active/55">
                  <div className="flex min-w-0 items-center gap-2.5">
                    <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-border bg-bg text-text-secondary">
                      <User className="h-3.5 w-3.5" aria-hidden="true" />
                    </div>
                    <div className="min-w-0 text-left">
                      <p className="truncate text-xs font-medium text-text">
                        {user ? user.full_name : "Not Signed In"}
                      </p>
                      <p className="truncate text-[11px] text-text-muted">
                        {user ? `${user.role} · ${user.email}` : "Sign in to access projects"}
                      </p>
                    </div>
                  </div>
                  <ChevronsUpDown className="h-3.5 w-3.5 shrink-0 text-text-muted" />
                </div>
              }
              items={
                isAuthenticated
                  ? [
                      {
                        id: "settings",
                        label: "Profile & Settings",
                        icon: <Settings className="h-3.5 w-3.5" />,
                        onSelect: () => navigate("/settings"),
                      },
                      {
                        id: "logout",
                        label: "Sign Out",
                        danger: true,
                        icon: <LogOut className="h-3.5 w-3.5" />,
                        onSelect: () => {
                          void logout().then(() => navigate("/login"));
                        },
                      },
                    ]
                  : [
                      {
                        id: "login",
                        label: "Sign In",
                        icon: <LogIn className="h-3.5 w-3.5" />,
                        onSelect: () => navigate("/login"),
                      },
                      {
                        id: "register",
                        label: "Create Account",
                        icon: <UserPlus className="h-3.5 w-3.5" />,
                        onSelect: () => navigate("/register"),
                      },
                      {
                        id: "settings",
                        label: "Settings",
                        icon: <Settings className="h-3.5 w-3.5" />,
                        onSelect: () => navigate("/settings"),
                      },
                    ]
              }
            />
          </div>
        </aside>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-[var(--topbar-height)] shrink-0 items-center justify-between gap-2 border-b border-border bg-bg px-4">
          <div className="flex min-w-0 items-center gap-2 text-[13px]">
            <Tooltip content={sidebarOpen ? "Collapse sidebar" : "Expand sidebar"}>
              <button
                type="button"
                onClick={() => setSidebarOpen((open) => !open)}
                aria-label="Toggle sidebar"
                className="rounded-md p-1 text-text-secondary transition-colors hover:bg-surface-active hover:text-text"
              >
                <PanelLeft className="h-4 w-4" aria-hidden="true" />
              </button>
            </Tooltip>
            <span className="hidden text-text-secondary whitespace-nowrap sm:inline">
              {meta.section}
            </span>
            <span className="hidden text-text-muted sm:inline" aria-hidden="true">
              /
            </span>
            <span className="truncate font-medium text-text">{meta.title}</span>
            <Star
              className="ml-0.5 hidden h-3.5 w-3.5 text-text-muted sm:block"
              aria-hidden="true"
            />
          </div>

          <nav className="hidden items-center gap-0.5 lg:flex" aria-label="Module views">
            {visibleTopbarTabs.map((tab) => (
              <NavLink
                key={tab.to}
                to={tab.to}
                end={"end" in tab ? tab.end : false}
                className={({ isActive }) =>
                  cn(
                    "rounded-md px-2.5 py-1 text-xs font-medium whitespace-nowrap transition-colors",
                    isActive
                      ? "bg-surface-active text-text"
                      : "text-text-secondary hover:text-text",
                  )
                }
              >
                {tab.label}
              </NavLink>
            ))}
          </nav>

          <div className="flex items-center gap-1.5">
            {!isViewer && (
              <Button
                variant="primary"
                size="sm"
                leftIcon={<Plus className="h-3.5 w-3.5" aria-hidden="true" />}
                onClick={() => navigate("/test-execution")}
              >
                New Run
              </Button>
            )}

            <Dropdown
              trigger={
                <Button variant="ghost" size="sm" aria-label="More actions" className="px-1.5">
                  <MoreHorizontal className="h-4 w-4" aria-hidden="true" />
                </Button>
              }
              items={[
                ...(!isViewer
                  ? [
                      {
                        id: "ai",
                        label: "AI Test Generator",
                        icon: <Sparkles className="h-3.5 w-3.5" />,
                        onSelect: () => navigate("/ai-generator"),
                      },
                    ]
                  : []),
                {
                  id: "reports",
                  label: "Export Reports",
                  icon: <FileBarChart2 className="h-3.5 w-3.5" />,
                  onSelect: () => navigate("/reports"),
                },
                {
                  id: "health",
                  label: "Refresh Live Health",
                  icon: <RefreshCw className="h-3.5 w-3.5" />,
                  onSelect: () => onRefreshHealth?.(),
                },
                ...(!isAuthenticated
                  ? [
                      {
                        id: "login",
                        label: "Login Screen",
                        icon: <LogIn className="h-3.5 w-3.5" />,
                        onSelect: () => navigate("/login"),
                      },
                    ]
                  : []),
              ]}
            />
          </div>
        </header>

        <main className="flex-1 p-4 md:p-5">{children}</main>
      </div>

      <Modal
        open={searchOpen}
        onClose={() => {
          setSearchOpen(false);
          setQuickQuery("");
        }}
        title="Quick Navigation"
        description="Jump to any TestFlow module."
      >
        <div className="space-y-3">
          <Input
            autoFocus
            placeholder="Type a page name…"
            value={quickQuery}
            onChange={(e) => setQuickQuery(e.target.value)}
            leadingIcon={<Search className="h-3.5 w-3.5" />}
          />
          <div className="max-h-64 space-y-0.5 overflow-y-auto">
            {filteredLinks.length === 0 ? (
              <p className="py-6 text-center text-xs text-text-muted">No matching pages.</p>
            ) : (
              filteredLinks.map(({ to, label, icon: Icon }) => (
                <button
                  key={to}
                  type="button"
                  onClick={() => {
                    setSearchOpen(false);
                    setQuickQuery("");
                    navigate(to);
                  }}
                  className="flex w-full items-center gap-2.5 rounded-md px-2.5 py-2 text-left text-xs text-text-secondary transition-colors hover:bg-surface-active hover:text-text"
                >
                  <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  <span>{label}</span>
                </button>
              ))
            )}
          </div>
        </div>
      </Modal>
    </div>
  );
}
