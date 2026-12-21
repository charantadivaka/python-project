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

export interface AvailableSlot {
  provider_id: string;
  provider_name: string;
  start_at: string;
  end_at: string;
  local_start: string;
  local_end: string;
}

export interface SlotsResponse {
  location: string;
  timezone: string;
  service: string;
  date: string;
  slots: AvailableSlot[];
}

export interface SlotHoldResponse {
  hold_token: string;
  provider: string;
  start_at: string;
  end_at: string;
  expires_at: string;
}

export type AppointmentStatus =
  | "PENDING"
  | "CONFIRMED"
  | "CHECKED_IN"
  | "IN_SERVICE"
  | "COMPLETED"
  | "CANCELLED"
  | "NO_SHOW";

export interface AppointmentRecord {
  id: string;
  reference_code: string;
  status: AppointmentStatus;
  location: string;
  location_name: string;
  location_slug: string;
  location_timezone: string;
  service: string;
  service_name: string;
  duration_minutes: number;
  provider: string;
  provider_name: string;
  customer: string;
  customer_name: string;
  customer_email: string;
  start_at: string;
  end_at: string;
  notes: string;
  rescheduled_from: string | null;
  cancellation_reason: string;
  cancelled_at: string | null;
  created_at: string;
  updated_at: string;
}

export type QueueStatus =
  | "WAITING"
  | "CALLED"
  | "IN_SERVICE"
  | "SKIPPED"
  | "COMPLETED"
  | "CANCELLED"
  | "NO_SHOW";

export interface QueueEntryRecord {
  id: string;
  location: string;
  location_name: string;
  location_slug: string;
  service: string;
  service_name: string;
  provider: string | null;
  provider_name: string | null;
  appointment: string | null;
  customer_name: string;
  queue_date: string;
  token_number: string;
  priority_score: number;
  status: QueueStatus;
  counter_label: string;
  recall_count: number;
  position: number;
  estimated_wait_minutes: number;
  joined_at: string;
  called_at: string | null;
  service_started_at: string | null;
  completed_at: string | null;
}

export interface QueueBoardSnapshot {
  location: string;
  location_name: string;
  timezone: string;
  queue_date: string;
  active_counters: number;
  now_serving: QueueEntryRecord[];
  waiting: QueueEntryRecord[];
  skipped: QueueEntryRecord[];
}

export type NotificationChannel = "EMAIL" | "SMS";
export type NotificationStatus = "PENDING" | "SENT" | "FAILED" | "SKIPPED";

export interface NotificationLogRecord {
  id: string;
  channel: NotificationChannel;
  event_type: string;
  recipient_address: string;
  subject: string;
  body: string;
  status: NotificationStatus;
  provider_message_id: string;
  error_message: string;
  sent_at: string | null;
  created_at: string;
}

export interface AnalyticsOverview {
  start_date: string;
  end_date: string;
  location: string;
  total_appointments: number;
  confirmed_appointments: number;
  completed_appointments: number;
  cancelled_appointments: number;
  no_show_appointments: number;
  cancellation_rate_percent: number;
  no_show_rate_percent: number;
  utilization_percent: number;
  total_queue_entries: number;
  walkin_queue_entries: number;
  scheduled_queue_entries: number;
  avg_wait_minutes: number;
  avg_service_minutes: number;
}

export interface AnalyticsTrendPoint {
  date: string;
  bookings: number;
  completed: number;
  cancelled: number;
  no_show: number;
  walkins: number;
}

export interface AnalyticsTrendsResponse {
  start_date: string;
  end_date: string;
  location: string;
  series: AnalyticsTrendPoint[];
}

export interface AnalyticsPeakHourPoint {
  hour: number;
  label: string;
  appointments: number;
  walkins: number;
  total: number;
}

export interface AnalyticsPeakHoursResponse {
  start_date: string;
  end_date: string;
  location: string;
  hours: AnalyticsPeakHourPoint[];
}

export interface AnalyticsServiceBreakdown {
  service_id: string;
  service_name: string;
  location_name: string;
  bookings: number;
  completed: number;
  estimated_revenue: string;
}

export interface AnalyticsProviderBreakdown {
  provider_id: string;
  provider_name: string;
  location_name: string;
  total_bookings: number;
  completed_bookings: number;
  no_show_bookings: number;
  avg_service_minutes: number;
}

export interface AnalyticsBreakdownResponse {
  start_date: string;
  end_date: string;
  location: string;
  by_service: AnalyticsServiceBreakdown[];
  by_provider: AnalyticsProviderBreakdown[];
}

export interface AuditLogRecord {
  id: string;
  actor: string | null;
  actor_email: string | null;
  action: string;
  entity_type: string;
  entity_id: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

