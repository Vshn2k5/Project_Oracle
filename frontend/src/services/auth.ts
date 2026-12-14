import {
  getApiBaseUrl,
  getRuntimeMode,
  isAuthenticatedMode,
  isLocalIntegrationMode,
  isPreviewDataMode,
  type AppRuntimeMode,
} from '../config/runtimeMode';
import type { LoginFormValues } from '../schemas/authSchema';
import type { AuthResponse, UserProfile } from '../types/auth';

const LOCAL_INTEGRATION_USER: UserProfile = {
  id: 'usr_local_readonly',
  username: 'local-workspace',
  name: 'Local Workspace',
  email: 'local@localhost',
  role: 'Local Read-Only Session (Unauthenticated Backend)',
  department: 'Project Oracle Local Dev',
};

const USER_STORAGE_KEY = 'oracle_user';
const TOKEN_STORAGE_KEY = 'oracle_token';

class AuthService {
  private currentUser: UserProfile | null = null;
  private token: string | null = null;

  constructor() {
    const mode = getRuntimeMode();
    if (mode === 'local_integration') {
      // Clear any leftover mock tokens from earlier sessions so no fabricated token is sent
      localStorage.removeItem(TOKEN_STORAGE_KEY);
      const savedUser = localStorage.getItem(USER_STORAGE_KEY);
      if (savedUser) {
        try {
          const parsed = JSON.parse(savedUser) as UserProfile;
          this.currentUser = parsed;
        } catch {
          this.currentUser = LOCAL_INTEGRATION_USER;
        }
      } else {
        this.currentUser = LOCAL_INTEGRATION_USER;
      }
      this.token = null;
      return;
    }

    const savedUser = localStorage.getItem(USER_STORAGE_KEY);
    const savedToken = localStorage.getItem(TOKEN_STORAGE_KEY);
    if (savedUser && (savedToken || mode === 'preview')) {
      try {
        this.currentUser = JSON.parse(savedUser) as UserProfile;
        this.token = mode === 'authenticated' ? savedToken : null;
      } catch {
        this.clearSession();
      }
    }
  }

  getMode(): AppRuntimeMode {
    return getRuntimeMode();
  }

  isPreviewMode(): boolean {
    return isPreviewDataMode();
  }

  /** Kept for compatibility; strictly reflects preview mode, NOT data retrieval disablement. */
  isMockAuthEnabled(): boolean {
    return isPreviewDataMode();
  }

  isLocalIntegration(): boolean {
    return isLocalIntegrationMode();
  }

  isBackendAuthenticated(): boolean {
    return isAuthenticatedMode() && Boolean(this.token);
  }

  async login(credentials: LoginFormValues): Promise<AuthResponse> {
    const mode = getRuntimeMode();
    if (mode === 'preview') {
      return this.previewLogin(credentials);
    }
    if (mode === 'local_integration') {
      return this.localWorkspaceEnter(credentials);
    }
    return this.fastApiLogin(credentials);
  }

  private async localWorkspaceEnter(credentials: LoginFormValues): Promise<AuthResponse> {
    const label = credentials.username.trim() || 'Local Workspace';
    const workspaceUser: UserProfile = {
      ...LOCAL_INTEGRATION_USER,
      username: label,
      name: label,
      email: label.includes('@') ? label : 'local@localhost',
    };
    this.currentUser = workspaceUser;
    this.token = null;
    if (credentials.rememberMe) {
      localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(workspaceUser));
    }
    return { success: true, user: workspaceUser };
  }

  private async fastApiLogin(credentials: LoginFormValues): Promise<AuthResponse> {
    try {
      const apiBaseUrl = getApiBaseUrl();
      const response = await fetch(`${apiBaseUrl}/auth/login`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Accept: 'application/json',
        },
        body: JSON.stringify({
          username: credentials.username,
          password: credentials.password,
          remember_me: credentials.rememberMe,
        }),
      });

      if (response.status === 404 || response.status === 501) {
        return {
          success: false,
          error:
            'Backend authentication endpoints are not yet implemented in Stage 8.1. Use VITE_APP_MODE=local_integration for localhost read-only access or VITE_APP_MODE=preview for mock UI exploration.',
        };
      }

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        return {
          success: false,
          error: errorData.detail || 'Authentication failed. Please verify your credentials.',
        };
      }

      const data = await response.json();
      const token = data.access_token || data.token;
      if (!token || typeof token !== 'string') {
        return {
          success: false,
          error: 'Authentication response omitted a verified access token.',
        };
      }

      const user: UserProfile = data.user || {
        id: data.user_id || 'usr_authenticated',
        username: credentials.username,
        name: data.full_name || credentials.username,
        email: credentials.username,
        role: data.role || 'Workspace user',
        department: data.department || 'Project Oracle',
      };

      if (credentials.rememberMe) {
        this.saveSession(user, token);
      } else {
        this.currentUser = user;
        this.token = token;
      }

      return { success: true, user, token };
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Network error';
      return {
        success: false,
        error: `Could not connect to the Oracle authentication service (${message}).`,
      };
    }
  }

  private async previewLogin(credentials: LoginFormValues): Promise<AuthResponse> {
    await new Promise((resolve) => setTimeout(resolve, 250));
    const username = credentials.username.trim();
    const displayName = username.includes('@')
      ? username.split('@')[0].replace('.', ' ').replace(/\b\w/g, (c) => c.toUpperCase())
      : username;

    const previewUser: UserProfile = {
      id: 'usr_preview_local',
      username,
      name: displayName || 'Preview User',
      email: username || 'preview@local',
      role: 'Preview Mode · Credentials Not Verified',
      department: 'UI Preview Only',
    };

    if (credentials.rememberMe) {
      localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(previewUser));
    }
    this.currentUser = previewUser;
    this.token = null;

    return { success: true, user: previewUser };
  }

  private saveSession(user: UserProfile, token: string): void {
    this.currentUser = user;
    this.token = token;
    localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(user));
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  }

  private clearSession(): void {
    this.currentUser = null;
    this.token = null;
    localStorage.removeItem(USER_STORAGE_KEY);
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }

  logout(): void {
    this.clearSession();
    if (isLocalIntegrationMode()) {
      this.currentUser = LOCAL_INTEGRATION_USER;
    }
  }

  getCurrentUser(): UserProfile | null {
    if (!this.currentUser && isLocalIntegrationMode()) {
      this.currentUser = LOCAL_INTEGRATION_USER;
    }
    return this.currentUser;
  }

  getToken(): string | null {
    return isAuthenticatedMode() ? this.token : null;
  }

  isAuthenticated(): boolean {
    if (isAuthenticatedMode()) return Boolean(this.currentUser && this.token);
    return Boolean(this.currentUser);
  }

  updateUser(user: UserProfile): void {
    this.currentUser = user;
    if (localStorage.getItem(USER_STORAGE_KEY)) {
      localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(user));
    }
  }
}

export const authService = new AuthService();
