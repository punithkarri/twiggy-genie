import React from 'react';
import { AlertTriangle, CheckCircle2, Clock, MapPin, ShieldCheck, X } from 'lucide-react';
import type { OrderPreview } from '../types';

export function OrderPreviewCard({
  preview,
  busy,
  resolved = false,
  onConfirm,
  onConfirmHighValue,
  onCancel,
}: {
  preview: OrderPreview;
  busy: boolean;
  resolved?: boolean;
  onConfirm: (confirmationId: string) => void;
  onConfirmHighValue: (confirmationId: string) => void;
  onCancel: () => void;
}) {
  return (
    <div className="mt-3 rounded-2xl border-2 border-brand-200 bg-brand-50/40 p-4 shadow-sm space-y-3">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-brand-500 text-white">
            <ShieldCheck className="h-4 w-4" />
          </div>
          <div>
            <h4 className="text-sm font-bold text-neutral-900">Order Preview — Explicit Confirmation</h4>
            <p className="text-[11px] text-neutral-600">
              {preview.restaurant.name} · {preview.restaurant.city}
            </p>
          </div>
        </div>
        <span className="font-mono text-[10px] rounded bg-white px-2 py-0.5 border border-neutral-200 text-neutral-500">
          {preview.confirmation_id.slice(0, 14)}…
        </span>
      </div>

      <div className="rounded-xl bg-white border border-neutral-200 divide-y divide-neutral-100">
        {preview.items.map((item) => (
          <div key={item.dish_id} className="flex items-center justify-between px-3 py-2 text-xs">
            <span className="text-neutral-800">
              <strong>{item.quantity}×</strong> {item.name}
            </span>
            <span className="font-semibold text-neutral-900">₹{item.line_total.toFixed(2)}</span>
          </div>
        ))}
        <div className="flex items-center justify-between px-3 py-2.5 text-sm font-bold text-neutral-900 bg-neutral-50 rounded-b-xl">
          <span>Final Payable Total</span>
          <span>₹{preview.total_amount.toFixed(2)}</span>
        </div>
      </div>

      <div className="flex flex-wrap gap-3 text-xs text-neutral-600">
        <span className="inline-flex items-center gap-1">
          <MapPin className="h-3.5 w-3.5 text-brand-500" />
          {preview.delivery_address}
        </span>
        <span className="inline-flex items-center gap-1">
          <Clock className="h-3.5 w-3.5 text-brand-500" />~{preview.estimated_eta_minutes} min est.
        </span>
      </div>

      {preview.requires_high_value_approval && (
        <div className="flex items-start gap-2 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900">
          <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-amber-600" />
          <div>
            <strong>Extra Confirmation Required (&gt; ₹{preview.high_value_threshold.toFixed(0)}):</strong>{' '}
            This order totals ₹{preview.total_amount.toFixed(2)}. Please explicitly approve this high-value order to place it.
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2 pt-1">
        {resolved ? (
          <span className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-50 border border-emerald-200 px-3 py-1.5 text-xs font-semibold text-emerald-700">
            <CheckCircle2 className="h-4 w-4" />
            Preview completed / superseded
          </span>
        ) : preview.requires_high_value_approval ? (
          <>
            <button
              type="button"
              disabled={busy}
              onClick={() => onConfirmHighValue(preview.confirmation_id)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-amber-600 px-4 py-2 text-xs font-semibold text-white hover:bg-amber-700 disabled:opacity-50"
            >
              <CheckCircle2 className="h-4 w-4" />
              Approve &amp; Place ₹{preview.total_amount.toFixed(0)} Order
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={onCancel}
              className="inline-flex items-center gap-1 rounded-xl border border-neutral-300 bg-white px-3 py-2 text-xs font-semibold text-neutral-700 hover:bg-neutral-50"
            >
              <X className="h-3.5 w-3.5" />
              Cancel
            </button>
          </>
        ) : (
          <>
            <button
              type="button"
              disabled={busy}
              onClick={() => onConfirm(preview.confirmation_id)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-brand-600 px-4 py-2 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
            >
              <CheckCircle2 className="h-4 w-4" />
              Confirm &amp; Place Order (₹{preview.total_amount.toFixed(0)})
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={onCancel}
              className="inline-flex items-center gap-1 rounded-xl border border-neutral-300 bg-white px-3 py-2 text-xs font-semibold text-neutral-700 hover:bg-neutral-50"
            >
              <X className="h-3.5 w-3.5" />
              Cancel
            </button>
          </>
        )}
      </div>
    </div>
  );
}
