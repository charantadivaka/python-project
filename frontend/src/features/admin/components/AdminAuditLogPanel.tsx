import { useQuery } from "@tanstack/react-query";
import { RefreshCw, ShieldCheck } from "lucide-react";
import { useState } from "react";

import { extractApiErrorMessage } from "../../../shared/api/client";
import { adminAuditLogsApi } from "../api";

const AUDIT_ACTION_OPTIONS = [
  "APPOINTMENT_CANCELLED",
  "APPOINTMENT_RESCHEDULED",
  "QUEUE_NO_SHOW",
  "ANALYTICS_EXPORTED",
  "ADMIN_LOCATION_CREATED",
  "ADMIN_LOCATION_UPDATED",
  "ADMIN_LOCATION_DELETED",
  "ADMIN_SERVICE_CREATED",
  "ADMIN_SERVICE_UPDATED",
  "ADMIN_SERVICE_DELETED",
];

const ENTITY_TYPE_OPTIONS = [
  "Appointment",
  "QueueEntry",
  "AnalyticsReport",
  "Location",
  "Service",
];

export function AdminAuditLogPanel() {
  const [actionFilter, setActionFilter] = useState("");
  const [entityTypeFilter, setEntityTypeFilter] = useState("");

  const auditLogsQuery = useQuery({
    queryKey: ["admin-audit-logs", actionFilter, entityTypeFilter],
    queryFn: () =>
      adminAuditLogsApi.list({
        action: actionFilter || undefined,
        entity_type: entityTypeFilter || undefined,
      }),
  });

  const logs = auditLogsQuery.data ?? [];

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-5 w-5 text-indigo-600" />
          <h2 className="text-lg font-semibold text-slate-900">
            Platform Audit Trail
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Filter Audit Action"
            value={actionFilter}
            onChange={(e) => setActionFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
          >
            <option value="">All Actions</option>
            {AUDIT_ACTION_OPTIONS.map((action) => (
              <option key={action} value={action}>
                {action}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter Entity Type"
            value={entityTypeFilter}
            onChange={(e) => setEntityTypeFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
          >
            <option value="">All Entities</option>
            {ENTITY_TYPE_OPTIONS.map((entityType) => (
              <option key={entityType} value={entityType}>
                {entityType}
              </option>
            ))}
          </select>

          <button
            type="button"
            onClick={() => auditLogsQuery.refetch()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-4 w-4" />
            Refresh
          </button>
        </div>
      </div>

      {auditLogsQuery.isLoading ? (
        <p className="text-sm text-slate-500">Loading audit logs...</p>
      ) : auditLogsQuery.isError ? (
        <div
          role="alert"
          className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700"
        >
          {extractApiErrorMessage(auditLogsQuery.error)}
        </div>
      ) : logs.length === 0 ? (
        <p className="text-sm text-slate-500">No matching audit events.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <th className="py-2 pr-3">Timestamp</th>
                <th className="py-2 pr-3">Actor</th>
                <th className="py-2 pr-3">Action</th>
                <th className="py-2 pr-3">Entity</th>
                <th className="py-2">Metadata</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {logs.map((entry) => (
                <tr key={entry.id}>
                  <td className="whitespace-nowrap py-2.5 pr-3 font-mono text-xs text-slate-600">
                    {new Date(entry.created_at).toLocaleString()}
                  </td>
                  <td className="py-2.5 pr-3 text-slate-700">
                    {entry.actor_email ?? "System"}
                  </td>
                  <td className="py-2.5 pr-3">
                    <span className="rounded bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700">
                      {entry.action}
                    </span>
                  </td>
                  <td className="py-2.5 pr-3 text-xs text-slate-700">
                    <span className="font-medium">{entry.entity_type}</span>
                    {entry.entity_id ? (
                      <span className="ml-1 font-mono text-slate-500">
                        ({entry.entity_id})
                      </span>
                    ) : null}
                  </td>
                  <td className="py-2.5 font-mono text-xs text-slate-600">
                    {Object.keys(entry.metadata ?? {}).length > 0
                      ? JSON.stringify(entry.metadata)
                      : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
