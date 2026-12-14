import apiClient from './client';
import type { AuthResponse } from '../../types/auth';
import type { LoginFormValues } from '../../schemas/authSchema';

export const authApi = {
  async login(credentials: LoginFormValues): Promise<AuthResponse> {
    const { data } = await apiClient.post<AuthResponse>('/auth/login', credentials);
    return data;
  },
  async logout(): Promise<void> {
    await apiClient.post('/auth/logout');
  },
};
