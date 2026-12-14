export interface UserProfile {
  id: string;
  username: string;
  name: string;
  email: string;
  role: string;
  department: string;
  avatarUrl?: string;
}

export interface AuthResponse {
  success: boolean;
  user?: UserProfile;
  token?: string;
  refreshToken?: string;
  error?: string;
}
