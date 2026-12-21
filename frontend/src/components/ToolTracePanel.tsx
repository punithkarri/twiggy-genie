import React, { useState } from 'react';
import { CheckCircle2, ChevronDown, ChevronRight, Loader2, Terminal, XCircle } from 'lucide-react';
import type { ToolTrace } from '../types';

export function ToolTracePanel({ traces }: { traces: ToolTrace[] }) {
  const [expanded, setExpanded] = useState(false);
  if (!traces || traces.length === 0) return null;

  return (
    <div className="mb-2 rounded-xl border border-neutral-200 bg-neutral-50/90 text-xs overflow-hidden">
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        className="flex w-full items-center justify-between px-3 py-2 text-left hover:bg-neutral-100 transition-colors"
      >
        <span className="flex items-center gap-2 font-medium text-neutral-700">
          <Terminal className="h-3.5 w-3.5 text-brand-600" />
          MCP Tool Trace ({traces.length})
        </span>
        <span className="flex items-center gap-2">
          <span className="flex items-center gap-1">
            {traces.map((t, i) => (
              <span
                key={`${t.name}-${i}`}
                className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                  t.status === 'running'
                    ? 'bg-brand-100 text-brand-700'
                    : t.ok
                    ? 'bg-emerald-100 text-emerald-700'
                    : 'bg-rose-100 text-rose-700'
                }`}
              >
                {t.name}
              </span>
            ))}
          </span>
          {expanded ? (
            <ChevronDown className="h-3.5 w-3.5 text-neutral-500" />
          ) : (
            <ChevronRight className="h-3.5 w-3.5 text-neutral-500" />
          )}
        </span>
      </button>

      {expanded && (
        <div className="divide-y divide-neutral-200 border-t border-neutral-200 bg-white">
          {traces.map((t, idx) => (
            <div key={`${t.name}-${idx}`} className="px-3 py-2 space-y-1">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 font-mono font-semibold text-neutral-800">
                  {t.status === 'running' ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin text-brand-600" />
                  ) : t.ok ? (
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                  ) : (
                    <XCircle className="h-3.5 w-3.5 text-rose-600" />
                  )}
                  {t.name}
                </span>
                {typeof t.duration_ms === 'number' && (
                  <span className="text-[11px] text-neutral-500">{t.duration_ms.toFixed(1)} ms</span>
                )}
              </div>
              {t.args && Object.keys(t.args).length > 0 && (
                <pre className="overflow-x-auto rounded bg-neutral-50 p-1.5 text-[10px] text-neutral-600">
                  {JSON.stringify(t.args, null, 2)}
                </pre>
              )}
              {t.error && (
                <p className="rounded bg-rose-50 px-2 py-1 text-[11px] text-rose-700 border border-rose-100">
                  <strong>{t.error.code}:</strong> {t.error.message}
                </p>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
