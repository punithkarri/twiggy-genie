import React, { useEffect, useState } from 'react';
import { RefreshCw, Radio } from 'lucide-react';
import { API_BASE, api, getStoredToken } from '../services/api';
import { OrderTimeline } from '../components/OrderTimeline';
import type { OrderRecord } from '../types';

export function OrdersPage() {
  const [orders, setOrders] = useState<OrderRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [cancellingId, setCancellingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadOrders = async () => {
    try {
      const res = await api.listOrders();
      setOrders(res.orders);
      setError(null);
    } catch (err: any) {
      setError(err?.message || 'Failed to load orders');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadOrders();
  }, []);

  // Live SSE updates for the most recent active order (G3)
  useEffect(() => {
    const activeOrder = orders.find(
      (o) => o.status !== 'DELIVERED' && o.status !== 'CANCELLED'
    );
    const token = getStoredToken();
    if (!activeOrder || !token) return;

    const url = `${API_BASE}/api/orders/${encodeURIComponent(activeOrder.order_id)}/stream?token=${encodeURIComponent(token)}`;
    const es = new EventSource(url);

    const handleUpdate = (ev: MessageEvent) => {
      try {
        const updated: OrderRecord = JSON.parse(ev.data);
        setOrders((prev) =>
          prev.map((o) => (o.order_id === updated.order_id ? updated : o))
        );
      } catch {
        // ignore parse errors
      }
    };

    es.addEventListener('order_update', handleUpdate);
    es.addEventListener('order_complete', (ev) => {
      handleUpdate(ev as MessageEvent);
      es.close();
    });
    es.onerror = () => {
      es.close();
    };
    return () => es.close();
  }, [orders.map((o) => `${o.order_id}:${o.status}`).join('|')]);

  const handleCancel = async (orderId: string) => {
    setCancellingId(orderId);
    try {
      const updated = await api.cancelOrder(orderId, 'Cancelled from Orders page');
      setOrders((prev) => prev.map((o) => (o.order_id === updated.order_id ? updated : o)));
    } catch (err: any) {
      setError(err?.message || 'Could not cancel order');
    } finally {
      setCancellingId(null);
    }
  };

  return (
    <div className="max-w-3xl mx-auto p-6 space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-neutral-900">Your Orders</h2>
          <p className="text-sm text-neutral-500 flex items-center gap-1.5">
            <Radio className="h-3.5 w-3.5 text-emerald-500 animate-pulse" />
            Live restart-safe status timeline via SSE
          </p>
        </div>
        <button
          type="button"
          onClick={loadOrders}
          className="inline-flex items-center gap-1.5 rounded-xl border border-neutral-200 bg-white px-3 py-2 text-xs font-semibold text-neutral-700 hover:bg-neutral-50"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="py-12 text-center text-sm text-neutral-500">Loading orders...</div>
      ) : orders.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-neutral-300 bg-white py-14 text-center">
          <p className="text-sm font-semibold text-neutral-700">No orders yet</p>
          <p className="mt-1 text-xs text-neutral-500">
            Order something via Genie Chat or Explore restaurants to see live tracking here.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {orders.map((order) => (
            <OrderTimeline
              key={order.order_id}
              order={order}
              onCancel={handleCancel}
              cancelling={cancellingId === order.order_id}
            />
          ))}
        </div>
      )}
    </div>
  );
}
