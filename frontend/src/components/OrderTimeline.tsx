import React from 'react';
import { CheckCircle2, ChefHat, Circle, Clock, Home, Truck, XCircle } from 'lucide-react';
import type { OrderRecord } from '../types';

const STAGES: { key: OrderRecord['status']; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { key: 'PLACED', label: 'Placed', icon: CheckCircle2 },
  { key: 'ACCEPTED', label: 'Accepted', icon: Clock },
  { key: 'PREPARING', label: 'Preparing', icon: ChefHat },
  { key: 'OUT_FOR_DELIVERY', label: 'Out for Delivery', icon: Truck },
  { key: 'DELIVERED', label: 'Delivered', icon: Home },
];

export function OrderTimeline({
  order,
  onCancel,
  cancelling,
}: {
  order: OrderRecord;
  onCancel?: (orderId: string) => void;
  cancelling?: boolean;
}) {
  const isCancelled = order.status === 'CANCELLED';
  const activeIdx = STAGES.findIndex((s) => s.key === order.status);
  const eventMap = new Map(order.events.map((e) => [e.status, e]));

  return (
    <div className="rounded-2xl border border-neutral-200 bg-white p-4 shadow-sm space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-neutral-100">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="font-mono text-sm font-bold text-neutral-900">{order.order_id}</h3>
            <span
              className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                isCancelled
                  ? 'bg-rose-100 text-rose-700'
                  : order.status === 'DELIVERED'
                  ? 'bg-emerald-100 text-emerald-700'
                  : 'bg-brand-100 text-brand-700'
              }`}
            >
              {order.status.replace(/_/g, ' ')}
            </span>
          </div>
          <p className="mt-0.5 text-xs text-neutral-500">
            {order.restaurant.name} · ₹{order.total_amount.toFixed(2)} · ~{order.estimated_eta_minutes} min est.
          </p>
        </div>

        {order.can_cancel && onCancel && (
          <button
            type="button"
            disabled={cancelling}
            onClick={() => onCancel(order.order_id)}
            className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100 disabled:opacity-50"
          >
            {cancelling ? 'Cancelling...' : 'Cancel Order'}
          </button>
        )}
      </div>

      {isCancelled ? (
        <div className="flex items-center gap-2.5 rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-rose-800">
          <XCircle className="h-4 w-4 shrink-0" />
          <div>
            <strong>Order Cancelled</strong>
            {order.cancel_reason ? ` — ${order.cancel_reason}` : ''}
          </div>
        </div>
      ) : (
        <>
          {/* Mobile vertical timeline (prevents label overlap on narrow screens) */}
          <div className="space-y-3 sm:hidden">
            {STAGES.map((stage, idx) => {
              const done = idx <= activeIdx;
              const current = idx === activeIdx;
              const Icon = stage.icon || Circle;
              const ev = eventMap.get(stage.key);
              return (
                <div key={stage.key} className="flex items-center gap-3">
                  <div
                    className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full border-2 transition-all ${
                      done
                        ? current
                          ? 'border-brand-500 bg-brand-500 text-white ring-4 ring-brand-100'
                          : 'border-emerald-500 bg-emerald-500 text-white'
                        : 'border-neutral-200 bg-neutral-50 text-neutral-400'
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                  </div>
                  <div className="min-w-0 flex-1 flex items-center justify-between gap-2">
                    <span className={`text-xs font-semibold ${done ? 'text-neutral-900' : 'text-neutral-400'}`}>
                      {stage.label}
                    </span>
                    {ev && (
                      <span className="shrink-0 text-[10px] text-neutral-500">
                        {new Date(ev.occurred_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>

          {/* Desktop / tablet 5-column horizontal stepper */}
          <div className="hidden sm:grid sm:grid-cols-5 gap-2">
            {STAGES.map((stage, idx) => {
              const done = idx <= activeIdx;
              const current = idx === activeIdx;
              const Icon = stage.icon || Circle;
              const ev = eventMap.get(stage.key);
              return (
                <div key={stage.key} className="flex flex-col items-center text-center gap-1.5 min-w-0">
                  <div
                    className={`flex h-9 w-9 items-center justify-center rounded-full border-2 transition-all ${
                      done
                        ? current
                          ? 'border-brand-500 bg-brand-500 text-white ring-4 ring-brand-100'
                          : 'border-emerald-500 bg-emerald-500 text-white'
                        : 'border-neutral-200 bg-neutral-50 text-neutral-400'
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                  </div>
                  <span className={`text-[11px] font-semibold leading-tight break-words ${done ? 'text-neutral-900' : 'text-neutral-400'}`}>
                    {stage.label}
                  </span>
                  {ev && (
                    <span className="text-[10px] text-neutral-500">
                      {new Date(ev.occurred_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                    </span>
                  )}
                </div>
              );
            })}
          </div>
        </>
      )}

      <div className="rounded-xl bg-neutral-50 p-3 space-y-1 text-xs">
        {order.items.map((item) => (
          <div key={item.dish_id} className="flex justify-between text-neutral-700">
            <span>
              <strong>{item.quantity}×</strong> {item.name}
            </span>
            <span className="font-medium">₹{item.line_total.toFixed(2)}</span>
          </div>
        ))}
        <div className="pt-1.5 border-t border-neutral-200 text-[11px] text-neutral-500">
          Deliver to: {order.delivery_address}
        </div>
      </div>
    </div>
  );
}
