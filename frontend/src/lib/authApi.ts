const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api/v1";

export type AuthRole = "admin" | "tester" | "developer" | "viewer";

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  role: AuthRole;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
  expires_at: string;
  user: AuthUser;
}

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function parseError(res: Response): Promise<ApiError> {
  try {
    const body = (await res.json()) as {
      error?: { code?: string; message?: string; details?: { errors?: Array<{ msg?: string }> } };
    };
    const firstValidation = body.error?.details?.errors?.[0]?.msg;
    const message = firstValidation ?? body.error?.message ?? `Request failed (${res.status}).`;
    return new ApiError(res.status, body.error?.code ?? "HTTP_ERROR", message);
  } catch {
    return new ApiError(res.status, "HTTP_ERROR", `Request failed (${res.status}).`);
  }
}

export async function registerUser(payload: {
  full_name: string;
  email: string;
  password: string;
  role: "tester" | "developer" | "viewer";
}): Promise<AuthUser> {
  const res = await fetch(`${API_BASE_URL}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw await parseError(res);
  return (await res.json()) as AuthUser;
}

export async function loginUser(payload: {
  email: string;
  password: string;
}): Promise<TokenResponse> {
  const res = await fetch(`${API_BASE_URL}/auth/login`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw await parseError(res);
  return (await res.json()) as TokenResponse;
}

export async function refreshSession(): Promise<TokenResponse | null> {
  const res = await fetch(`${API_BASE_URL}/auth/refresh`, {
    method: "POST",
    credentials: "include",
  });
  if (!res.ok) return null;
  return (await res.json()) as TokenResponse;
}

export async function logoutUser(accessToken: string): Promise<void> {
  await fetch(`${API_BASE_URL}/auth/logout`, {
    method: "POST",
    credentials: "include",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
}

export async function updateUserProfile(
  accessToken: string,
  payload: { full_name: string },
): Promise<AuthUser> {
  const res = await fetch(`${API_BASE_URL}/auth/me`, {
    method: "PATCH",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw await parseError(res);
  return (await res.json()) as AuthUser;
}

export async function changeUserPassword(
  accessToken: string,
  payload: { current_password: string; new_password: string },
): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/auth/change-password`, {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw await parseError(res);
}
