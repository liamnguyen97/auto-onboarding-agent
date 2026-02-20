/**
 * Onboarding checklist / timeline rendered inside the chat session.
 */

'use client';

import { useMemo, useState } from "react";

export type PlanStatus = "pending" | "active" | "done" | "error";

export interface OnboardingPlanPhaseItem {
  label: string;
  status: PlanStatus;
}

export interface OnboardingPlanPhase {
  label: string;
  status: PlanStatus;
  items?: Record<string, OnboardingPlanPhaseItem>;
  metadata?: Record<string, any>;
}

export interface OnboardingPlan {
  version: number;
  generated_at?: string;
  order: string[];
  phases: Record<string, OnboardingPlanPhase>;
}

function statusBadge(status: PlanStatus) {
  switch (status) {
    case "done":
      return { icon: "✅", className: "bg-green-50 border-green-300 text-green-800" };
    case "active":
      return { icon: "⏳", className: "bg-yellow-50 border-yellow-300 text-yellow-800" };
    case "error":
      return { icon: "❌", className: "bg-red-50 border-red-300 text-red-800" };
    case "pending":
    default:
      return { icon: "⬜", className: "bg-gray-50 border-gray-300 text-gray-700" };
  }
}

export function OnboardingChecklist({
  plan,
  collapsible = false,
  defaultOpen = false,
}: {
  plan: OnboardingPlan;
  collapsible?: boolean;
  defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);

  const collectItems = useMemo(() => {
    const collectPhase = plan.phases["collect"];
    return collectPhase?.items ? Object.entries(collectPhase.items) : [];
  }, [plan.phases]);

  const doneCount = useMemo(
    () => collectItems.filter(([, item]) => item.status === "done").length,
    [collectItems],
  );
  const totalCount = collectItems.length;

  const header = (
    <div className="flex items-center justify-between">
      <div className="flex items-center gap-2 min-w-0">
        <span className="text-lg">🧾</span>
        <div className="font-semibold text-sm text-gray-900 truncate">
          Onboarding checklist
        </div>
      </div>

      <div className="flex items-center gap-2">
        {totalCount > 0 && (
          <div className="text-xs font-mono rounded-full border px-2 py-1 bg-gray-50 text-gray-700">
            {doneCount}/{totalCount}
          </div>
        )}
        {collapsible && (
          <span className="text-gray-500 text-sm">{open ? "▾" : "▸"}</span>
        )}
      </div>
    </div>
  );

  const content = (
    <div className="mt-2 space-y-2">
      {plan.order.map((phaseId) => {
        const phase = plan.phases[phaseId];
        if (!phase) return null;
        const badge = statusBadge(phase.status);

        return (
          <div key={phaseId} className="rounded-md border border-gray-200 p-2">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 min-w-0">
                <span className="text-sm">{badge.icon}</span>
                <span className="text-sm font-medium text-gray-900 truncate">
                  {phase.label}
                </span>
              </div>
              <span
                className={`text-[11px] border rounded-full px-2 py-0.5 ${badge.className}`}
              >
                {phase.status}
              </span>
            </div>

            {phaseId === "collect" && collectItems.length > 0 && (
              <div className="mt-2 grid grid-cols-1 gap-1">
                {collectItems.map(([fieldName, item]) => {
                  const itemBadge = statusBadge(item.status);
                  return (
                    <div
                      key={fieldName}
                      className="flex items-center justify-between rounded border border-gray-100 bg-gray-50 px-2 py-1"
                    >
                      <div className="flex items-center gap-2 min-w-0">
                        <span className="text-xs">{itemBadge.icon}</span>
                        <span className="text-xs text-gray-800 truncate">
                          {item.label}
                        </span>
                      </div>
                      <span className="text-[10px] text-gray-500">
                        {item.status}
                      </span>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );

  if (!collapsible) {
    return (
      <div className="mb-3 rounded-lg border-2 border-purple-200 bg-white p-3">
        {header}
        {content}
      </div>
    );
  }

  return (
    <div className="mb-3 rounded-lg border-2 border-purple-200 bg-white">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="w-full p-3 text-left hover:bg-gray-50 transition-colors"
        aria-expanded={open}
      >
        {header}
      </button>

      {open && (
        <div className="px-3 pb-3">
          <div className="max-h-64 overflow-y-auto">{content}</div>
        </div>
      )}
    </div>
  );
}
