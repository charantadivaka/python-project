import { Route, Routes } from "react-router-dom";

import { AdminDashboardPage } from "../features/admin/pages/AdminDashboardPage";
import { MyAppointmentsPage } from "../features/appointments/pages/MyAppointmentsPage";
import { ProtectedRoute } from "../features/auth/ProtectedRoute";
import { LoginPage } from "../features/auth/pages/LoginPage";
import { ProfilePage } from "../features/auth/pages/ProfilePage";
import { RegisterPage } from "../features/auth/pages/RegisterPage";
import { BookingWizardPage } from "../features/booking/pages/BookingWizardPage";
import { LocationDetailPage } from "../features/locations/pages/LocationDetailPage";
import { LocationsPage } from "../features/locations/pages/LocationsPage";
import { LiveTicketPage } from "../features/queue/pages/LiveTicketPage";
import { LobbyDisplayPage } from "../features/queue/pages/LobbyDisplayPage";
import { QueueCheckInPage } from "../features/queue/pages/QueueCheckInPage";
import { StaffDeskPage } from "../features/staff/pages/StaffDeskPage";
import { HomePage } from "./HomePage";
import { Layout } from "./Layout";

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/display/:locationSlug" element={<LobbyDisplayPage />} />
      <Route element={<Layout />}>
        <Route path="/" element={<HomePage />} />
        <Route path="/locations" element={<LocationsPage />} />
        <Route path="/locations/:slug" element={<LocationDetailPage />} />
        <Route path="/queue/ticket/:ticketId" element={<LiveTicketPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />

        <Route
          path="/profile"
          element={
            <ProtectedRoute>
              <ProfilePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/book"
          element={
            <ProtectedRoute>
              <BookingWizardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/queue"
          element={
            <ProtectedRoute>
              <QueueCheckInPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/my-appointments"
          element={
            <ProtectedRoute>
              <MyAppointmentsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/staff"
          element={
            <ProtectedRoute allowedRoles={["STAFF", "PROVIDER", "ADMIN"]}>
              <StaffDeskPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/admin"
          element={
            <ProtectedRoute allowedRoles={["ADMIN"]}>
              <AdminDashboardPage />
            </ProtectedRoute>
          }
        />
      </Route>
    </Routes>
  );
}
