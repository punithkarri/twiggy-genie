import React from 'react';
import { Clock, Plus, Star, Store } from 'lucide-react';
import type { DishSummary, RestaurantCard } from '../types';
import { AllergenPills, DietBadge, SpiceBadge } from './Badges';

export function DishMiniCard({
  dish,
  onAdd,
  addingId,
}: {
  dish: DishSummary;
  onAdd: (dishId: string) => void;
  addingId?: string | null;
}) {
  return (
    <div className="flex items-start justify-between gap-3 rounded-xl border border-neutral-200 bg-white p-3 hover:border-brand-300 transition-colors">
      <div className="space-y-1 min-w-0">
        <div className="flex flex-wrap items-center gap-1.5">
          <DietBadge vegType={dish.veg_type} jainFriendly={dish.jain_friendly} />
          <SpiceBadge level={dish.spice_level} />
          <span className="font-mono text-[10px] text-neutral-400">{dish.id}</span>
        </div>
        <h4 className="font-semibold text-sm text-neutral-900 truncate">{dish.name}</h4>
        <div className="flex flex-wrap items-center gap-2 text-xs text-neutral-600">
          <span className="font-bold text-neutral-900">₹{dish.price.toFixed(0)}</span>
          <span className="inline-flex items-center gap-0.5 text-amber-600">
            <Star className="h-3 w-3 fill-amber-400 text-amber-400" />
            {dish.rating.toFixed(1)}
          </span>
          <span className="inline-flex items-center gap-0.5 text-neutral-500">
            <Clock className="h-3 w-3" />~{dish.estimated_eta_minutes}m
          </span>
        </div>
        <AllergenPills allergens={dish.allergens} />
      </div>
      <button
        type="button"
        disabled={addingId === dish.id}
        onClick={() => onAdd(dish.id)}
        className="shrink-0 inline-flex items-center gap-1 rounded-lg bg-brand-500 px-2.5 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-brand-600 disabled:opacity-50 transition-colors"
      >
        <Plus className="h-3.5 w-3.5" />
        {addingId === dish.id ? 'Adding...' : 'Add'}
      </button>
    </div>
  );
}

export function RestaurantCardsList({
  restaurants,
  onAddDish,
  onOpenMenu,
  addingId,
}: {
  restaurants: RestaurantCard[];
  onAddDish: (dishId: string) => void;
  onOpenMenu?: (restaurantId: string) => void;
  addingId?: string | null;
}) {
  if (!restaurants || restaurants.length === 0) return null;
  return (
    <div className="mt-3 space-y-3">
      {restaurants.map((r) => (
        <div
          key={r.id}
          className="rounded-2xl border border-neutral-200 bg-white p-3.5 shadow-sm hover:shadow-md transition-shadow"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-neutral-100">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-50 text-brand-600">
                <Store className="h-4.5 w-4.5" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="font-bold text-sm text-neutral-900">{r.name}</h3>
                  <span className="font-mono text-[10px] text-neutral-400">{r.id}</span>
                  {!r.is_open && (
                    <span className="rounded bg-rose-100 px-1.5 py-0.5 text-[10px] font-semibold text-rose-700">
                      Closed
                    </span>
                  )}
                </div>
                <p className="text-xs text-neutral-500">
                  {r.cuisine} · {r.city} · {r.open_hours}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2 text-xs">
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 font-semibold text-emerald-700">
                <Star className="h-3 w-3 fill-emerald-600 text-emerald-600" />
                {r.rating.toFixed(1)}
              </span>
              <span
                title="Estimated using Haversine distance + prep time"
                className="inline-flex items-center gap-1 rounded-full bg-neutral-100 px-2 py-0.5 font-medium text-neutral-700"
              >
                <Clock className="h-3 w-3" />~{r.estimated_eta_minutes} min
              </span>
              {onOpenMenu && (
                <button
                  type="button"
                  onClick={() => onOpenMenu(r.id)}
                  className="rounded-lg border border-brand-200 px-2.5 py-1 text-xs font-semibold text-brand-600 hover:bg-brand-50"
                >
                  Menu
                </button>
              )}
            </div>
          </div>

          {r.sample_dishes && r.sample_dishes.length > 0 && (
            <div className="mt-2.5 grid gap-2 sm:grid-cols-2">
              {r.sample_dishes.slice(0, 4).map((d) => (
                <DishMiniCard key={d.id} dish={d} onAdd={onAddDish} addingId={addingId} />
              ))}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
