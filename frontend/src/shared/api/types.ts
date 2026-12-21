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

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface BranchLocation {
  id: string;
  name: string;
  slug: string;
  address: string;
  phone_number: string;
  timezone: string;
  checkin_window_minutes: number;
  max_walkin_queue_size: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface BranchService {
  id: string;
  location: string;
  location_name: string;
  name: string;
  description: string;
  duration_minutes: number;
  buffer_before_minutes: number;
  buffer_after_minutes: number;
  total_slot_minutes: number;
  queue_prefix: string;
  price: string;
  is_walkin_enabled: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export type ProviderStatus = "AVAILABLE" | "BUSY" | "BREAK" | "OFFLINE";

export interface ProviderProfile {
  id: string;
  user?: string;
  display_name: string;
  bio: string;
  avatar: string | null;
  location: string;
  location_name: string;
  services: string[];
  is_accepting_walkins: boolean;
  current_status: ProviderStatus;
  is_active?: boolean;
}

export interface AvailabilityRule {
  id: string;
  provider: string;
  day_of_week: number;
  day_name: string;
  start_time: string;
  end_time: string;
  is_active: boolean;
}

export interface TimeOffBlock {
  id: string;
  provider: string;
  start_at: string;
  end_at: string;
  reason: string;
  created_at: string;
}
