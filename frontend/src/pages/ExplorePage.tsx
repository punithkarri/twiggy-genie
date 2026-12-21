import React, { useEffect, useState } from 'react';
import { Filter, Search, X } from 'lucide-react';
import { api } from '../services/api';
import { DishMiniCard, RestaurantCardsList } from '../components/RestaurantCards';
import type { DishSummary, RestaurantCard } from '../types';

const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune'];
const CUISINES = ['Biryani', 'Chinese', 'Desserts', 'Healthy', 'North Indian', 'Seafood', 'South Indian', 'Street Food'];

export function ExplorePage({
  onAddDish,
  addingId,
}: {
  onAddDish: (dishId: string) => void;
  addingId?: string | null;
}) {
  const [query, setQuery] = useState('');
  const [city, setCity] = useState('');
  const [cuisine, setCuisine] = useState('');
  const [maxPrice, setMaxPrice] = useState('');
  const [minSpice, setMinSpice] = useState('');
  const [restaurants, setRestaurants] = useState<RestaurantCard[]>([]);
  const [note, setNote] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [menuData, setMenuData] = useState<{
    restaurant: RestaurantCard;
    dishes: DishSummary[];
    filtered_out_count: number;
  } | null>(null);

  const runSearch = async () => {
    setLoading(true);
    try {
      const res = await api.searchRestaurants({
        query: query || undefined,
        city: city || undefined,
        cuisine: cuisine || undefined,
        max_price: maxPrice ? Number(maxPrice) : undefined,
        min_spice: minSpice !== '' ? Number(minSpice) : undefined,
        limit: 12,
      });
      setRestaurants(res.restaurants);
      setNote(res.note);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    runSearch();
  }, []);

  const openMenu = async (restaurantId: string) => {
    const res = await api.getMenu(restaurantId);
    setMenuData(res);
  };

  return (
    <div className="max-w-5xl mx-auto p-6 space-y-5">
      <div>
        <h2 className="text-xl font-bold text-neutral-900">Explore Restaurants</h2>
        <p className="text-sm text-neutral-500">
          Live catalog filtered automatically by your profile diet and allergen restrictions.
        </p>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          runSearch();
        }}
        className="rounded-2xl border border-neutral-200 bg-white p-4 shadow-sm grid gap-3 sm:grid-cols-6"
      >
        <div className="sm:col-span-2 relative">
          <Search className="h-4 w-4 text-neutral-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Dish or restaurant..."
            className="w-full rounded-xl border border-neutral-300 pl-9 pr-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
          />
        </div>
        <select
          value={city}
          onChange={(e) => setCity(e.target.value)}
          className="rounded-xl border border-neutral-300 px-3 py-2 text-sm bg-white"
        >
          <option value="">My city</option>
          {CITIES.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
        <select
          value={cuisine}
          onChange={(e) => setCuisine(e.target.value)}
          className="rounded-xl border border-neutral-300 px-3 py-2 text-sm bg-white"
        >
          <option value="">All cuisines</option>
          {CUISINES.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
        <input
          type="number"
          value={maxPrice}
          onChange={(e) => setMaxPrice(e.target.value)}
          placeholder="Max ₹"
          className="rounded-xl border border-neutral-300 px-3 py-2 text-sm"
        />
        <div className="flex gap-2">
          <select
            value={minSpice}
            onChange={(e) => setMinSpice(e.target.value)}
            className="flex-1 rounded-xl border border-neutral-300 px-2 py-2 text-sm bg-white"
          >
            <option value="">Spice</option>
            <option value="3">3+ Spicy</option>
            <option value="4">4+ Hot</option>
          </select>
          <button
            type="submit"
            className="inline-flex items-center justify-center rounded-xl bg-brand-500 px-3 text-white hover:bg-brand-600"
            title="Apply filters"
          >
            <Filter className="h-4 w-4" />
          </button>
        </div>
      </form>

      {loading ? (
        <div className="py-12 text-center text-sm text-neutral-500">Searching restaurants...</div>
      ) : restaurants.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-neutral-300 bg-white p-8 text-center text-sm text-neutral-600">
          {note || 'No safe matching restaurants found.'}
        </div>
      ) : (
        <RestaurantCardsList
          restaurants={restaurants}
          onAddDish={onAddDish}
          onOpenMenu={openMenu}
          addingId={addingId}
        />
      )}

      {menuData && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="max-h-[85vh] w-full max-w-2xl overflow-hidden rounded-3xl bg-white shadow-2xl flex flex-col">
            <div className="flex items-center justify-between border-b border-neutral-200 px-5 py-4">
              <div>
                <h3 className="text-base font-bold text-neutral-900">
                  {menuData.restaurant.name} ({menuData.restaurant.id})
                </h3>
                <p className="text-xs text-neutral-500">
                  {menuData.restaurant.cuisine} · {menuData.restaurant.city} ·{' '}
                  {menuData.filtered_out_count} unsafe dish(es) hidden for your profile
                </p>
              </div>
              <button
                type="button"
                onClick={() => setMenuData(null)}
                className="rounded-lg p-1.5 text-neutral-500 hover:bg-neutral-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto p-5 grid gap-2.5 sm:grid-cols-2">
              {menuData.dishes.map((d) => (
                <DishMiniCard key={d.id} dish={d} onAdd={onAddDish} addingId={addingId} />
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
