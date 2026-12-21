import { createContext } from "react";

import type {
  RegisterPayload,
  UpdateProfilePayload,
  UserProfile,
} from "../../shared/api/types";

export interface AuthContextValue {
  user: UserProfile | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<UserProfile>;
  register: (payload: RegisterPayload) => Promise<UserProfile>;
  logout: () => void;
  updateProfile: (payload: UpdateProfilePayload) => Promise<UserProfile>;
}

export const AuthContext = createContext<AuthContextValue | null>(null);
