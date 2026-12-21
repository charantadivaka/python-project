import { apiClient } from "../../shared/api/client";
import type {
  AuthResponse,
  RegisterPayload,
  UpdateProfilePayload,
  UserProfile,
} from "../../shared/api/types";

export async function loginRequest(
  email: string,
  password: string
): Promise<AuthResponse> {
  const { data } = await apiClient.post<AuthResponse>("/auth/token/", {
    email,
    password,
  });
  return data;
}

export async function registerRequest(
  payload: RegisterPayload
): Promise<AuthResponse> {
  const { data } = await apiClient.post<AuthResponse>("/auth/register/", payload);
  return data;
}

export async function fetchMe(): Promise<UserProfile> {
  const { data } = await apiClient.get<UserProfile>("/auth/me/");
  return data;
}

export async function updateMe(
  payload: UpdateProfilePayload
): Promise<UserProfile> {
  const { data } = await apiClient.patch<UserProfile>("/auth/me/", payload);
  return data;
}
