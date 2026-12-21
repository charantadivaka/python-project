export type UserRole = "CUSTOMER" | "STAFF" | "PROVIDER" | "ADMIN";

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  phone_number: string;
  role: UserRole;
  timezone: string;
  email_notifications_enabled: boolean;
  sms_notifications_enabled: boolean;
  created_at: string;
}

export interface AuthResponse {
  access: string;
  refresh: string;
  user: UserProfile;
}

export interface RegisterPayload {
  email: string;
  full_name: string;
  phone_number?: string;
  password: string;
  timezone: string;
  email_notifications_enabled: boolean;
  sms_notifications_enabled: boolean;
}

export interface UpdateProfilePayload {
  full_name?: string;
  phone_number?: string;
  timezone?: string;
  email_notifications_enabled?: boolean;
  sms_notifications_enabled?: boolean;
}
