import React from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  MapPin,
  Minus,
  Plus,
  ShoppingBag,
  Trash2,
  Wallet,
} from 'lucide-react';
import type { CartState } from '../types';

export function CartSidebar({
  cart,
  busy,
  onUpdateQty,
  onRemove,
  onClear,
  onPreview,
}: {
  cart: CartState | null;
  busy: boolean;
  onUpdateQty: (dishId: string, qty: number) => void;
  onRemove: (dishId: string) => void;
  onClear: () => void;
  onPreview: () => void;
}) {
  const hasItems = Boolean(cart && cart.items.length > 0);
  const overBudget =
    cart && cart.budget_remaining !== null && cart.budget_remaining < 0;

  return (
    <aside className="flex h-full flex-col border-l border-neutral-200 bg-white">
      <div className="flex items-center justify-between border-b border-neutral-200 px-4 py-3.5">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
            <ShoppingBag className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-neutral-900">Your Cart</h2>
            <p className="text-[11px] text-neutral-500">
              {hasItems ? `${cart!.item_count} item(s) · v${cart!.cart_version}` : 'Empty'}
            </p>
          </div>
        </div>
        {hasItems && (
          <button
            type="button"
            disabled={busy}
            onClick={onClear}
            className="text-xs font-medium text-neutral-500 hover:text-rose-600 transition-colors"
          >
            Clear
          </button>
        )}
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {!hasItems ? (
          <div className="flex flex-col items-center justify-center py-12 text-center">
            <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-neutral-100 text-neutral-400">
              <ShoppingBag className="h-6 w-6" />
            </div>
            <p className="text-sm font-semibold text-neutral-700">Your cart is empty</p>
            <p className="mt-1 text-xs text-neutral-500 max-w-[200px]">
              Ask Genie to find something tasty or click Add on any dish card.
            </p>
          </div>
        ) : (
          <>
            {cart!.restaurant && (
              <div className="rounded-xl bg-brand-50/70 border border-brand-100 px-3 py-2.5">
                <p className="text-xs font-bold text-neutral-900">{cart!.restaurant.name}</p>
                <div className="mt-0.5 flex items-center gap-2 text-[11px] text-neutral-600">
                  <span className="inline-flex items-center gap-0.5">
                    <MapPin className="h-3 w-3 text-brand-500" />
                    {cart!.restaurant.city}
                  </span>
                  {cart!.estimated_eta_minutes && (
                    <span className="inline-flex items-center gap-0.5">
                      <Clock className="h-3 w-3 text-brand-500" />~{cart!.estimated_eta_minutes}m est.
                    </span>
                  )}
                </div>
              </div>
            )}

            <div className="space-y-2">
              {cart!.items.map((item) => (
                <div
                  key={item.id}
                  className="rounded-xl border border-neutral-200 p-2.5 bg-white"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="text-xs font-semibold text-neutral-900 truncate">{item.name}</p>
                      <p className="text-[11px] text-neutral-500">
                        ₹{item.unit_price.toFixed(0)} each ·{' '}
                        <span className="font-mono text-[10px]">{item.dish_id}</span>
                      </p>
                    </div>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => onRemove(item.dish_id)}
                      className="text-neutral-400 hover:text-rose-600 p-0.5"
                      title="Remove item"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  <div className="mt-2 flex items-center justify-between">
                    <div className="inline-flex items-center rounded-lg border border-neutral-200 bg-neutral-50">
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => onUpdateQty(item.dish_id, item.quantity - 1)}
                        className="p-1 text-neutral-700 hover:bg-neutral-200 rounded-l-lg disabled:opacity-40"
                      >
                        <Minus className="h-3 w-3" />
                      </button>
                      <span className="px-2.5 text-xs font-bold text-neutral-900">
                        {item.quantity}
                      </span>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => onUpdateQty(item.dish_id, item.quantity + 1)}
                        className="p-1 text-neutral-700 hover:bg-neutral-200 rounded-r-lg disabled:opacity-40"
                      >
                        <Plus className="h-3 w-3" />
                      </button>
                    </div>
                    <span className="text-xs font-bold text-neutral-900">
                      ₹{item.line_total.toFixed(2)}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </>
        )}
      </div>

      {hasItems && (
        <div className="border-t border-neutral-200 bg-neutral-50 p-4 space-y-3">
          {cart!.active_budget !== null && (
            <div
              className={`flex items-center justify-between rounded-lg px-2.5 py-2 text-xs border ${
                overBudget
                  ? 'bg-rose-50 border-rose-200 text-rose-700'
                  : 'bg-emerald-50 border-emerald-200 text-emerald-700'
              }`}
            >
              <span className="inline-flex items-center gap-1.5 font-medium">
                <Wallet className="h-3.5 w-3.5" />
                Budget ₹{cart!.active_budget.toFixed(0)}
              </span>
              <span className="font-bold">
                {overBudget
                  ? `Over by ₹${Math.abs(cart!.budget_remaining!).toFixed(0)}`
                  : `₹${cart!.budget_remaining!.toFixed(0)} left`}
              </span>
            </div>
          )}

          {cart!.requires_high_value_approval && (
            <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-2 text-[11px] text-amber-800">
              <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
              <span>Orders above ₹2,000 require an extra explicit confirmation step.</span>
            </div>
          )}

          <div className="space-y-1 text-xs">
            <div className="flex justify-between text-neutral-600">
              <span>Subtotal</span>
              <span>₹{cart!.subtotal.toFixed(2)}</span>
            </div>
            <div className="flex justify-between text-neutral-600">
              <span>Delivery fee</span>
              <span>{cart!.delivery_fee === 0 ? 'FREE (₹0)' : `₹${cart!.delivery_fee.toFixed(2)}`}</span>
            </div>
            <div className="flex justify-between text-neutral-600">
              <span>Tax (simulated)</span>
              <span>₹{cart!.tax_amount.toFixed(2)}</span>
            </div>
            <div className="flex justify-between border-t border-neutral-200 pt-1.5 text-sm font-bold text-neutral-900">
              <span>Total</span>
              <span>₹{cart!.total_amount.toFixed(2)}</span>
            </div>
          </div>

          {cart!.has_valid_confirmation && (
            <div className="flex items-center gap-1.5 text-[11px] font-medium text-emerald-700">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Preview ready for confirmation
            </div>
          )}

          <button
            type="button"
            disabled={busy || Boolean(overBudget)}
            onClick={onPreview}
            className="w-full rounded-xl bg-brand-500 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-brand-600 disabled:opacity-50 transition-colors"
          >
            {overBudget ? 'Exceeds Active Budget' : 'Preview & Confirm Order'}
          </button>
        </div>
      )}
    </aside>
  );
}
