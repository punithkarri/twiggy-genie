import type {
  CartState,
  ChatMessage,
  ConversationSummary,
  FavoriteSuggestion,
  MealContext,
  MetaInfo,
  OrderPreview,
  OrderRecord,
  RestaurantCard,
  UserProfile,
} from '../types';

export const API_BASE = (
  import.meta.env.VITE_API_BASE_URL ||
  (typeof window !== 'undefined' && window.location.hostname !== 'localhost' && window.location.hostname !== '127.0.0.1'
    ? window.location.origin
    : 'http://localhost:8000')
).replace(/\/$/, '');

const TOKEN_KEY = 'twiggy_genie_token';

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) {
      localStorage.setItem(TOKEN_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_KEY);
    }
  } catch {
    // ignore storage errors
  }
}

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let code = 'API_ERROR';
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      const detail = data?.detail || data?.error || data;
      if (typeof detail === 'object' && detail) {
        code = detail.code || code;
        message = detail.message || JSON.stringify(detail);
      } else if (typeof detail === 'string') {
        message = detail;
      }
    } catch {
      // keep default message
    }
    throw new ApiError(res.status, code, message);
  }
  return res.json();
}

export const api = {
  health: () =>
    request<{ status: string; gemini_configured: boolean; gemini_model: string }>('/health'),

  meta: () => request<MetaInfo>('/api/meta'),

  register: (payload: {
    email: string;
    password: string;
    full_name: string;
    city: string;
    address?: string;
    diet: string;
    allergens: string[];
    default_budget?: number | null;
  }) =>
    request<{ token: string; user: UserProfile }>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  login: (email: string, password: string) =>
    request<{ token: string; user: UserProfile }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),

  demoSession: () =>
    request<{ token: string; user: UserProfile }>('/api/auth/demo', {
      method: 'POST',
    }),

  getProfile: () => request<UserProfile>('/api/profile'),

  updateProfile: (payload: {
    full_name?: string;
    address?: string;
    city?: string;
    diet?: string;
    allergens?: string[];
    default_budget?: number | null;
    clear_budget?: boolean;
  }) =>
    request<UserProfile>('/api/profile', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  searchRestaurants: (params: Record<string, string | number | boolean | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '' && v !== null) qs.set(k, String(v));
    });
    return request<{ restaurants: RestaurantCard[]; total_matches: number; note: string | null }>(
      `/api/restaurants?${qs.toString()}`
    );
  },

  getMenu: (restaurantId: string) =>
    request<{
      restaurant: RestaurantCard;
      dishes: RestaurantCard['sample_dishes'];
      filtered_out_count: number;
      warning?: string;
    }>(`/api/restaurants/${encodeURIComponent(restaurantId)}/menu`),

  getCart: () => request<CartState>('/api/cart'),

  addToCart: (dish_id: string, quantity = 1, replace_cart = false) =>
    request<CartState>('/api/cart/items', {
      method: 'POST',
      body: JSON.stringify({ dish_id, quantity, replace_cart }),
    }),

  updateCartItem: (dish_id: string, quantity: number) =>
    request<CartState>(`/api/cart/items/${encodeURIComponent(dish_id)}`, {
      method: 'PATCH',
      body: JSON.stringify({ quantity }),
    }),

  removeCartItem: (dish_id: string) =>
    request<CartState>(`/api/cart/items/${encodeURIComponent(dish_id)}`, {
      method: 'DELETE',
    }),

  clearCart: () => request<CartState>('/api/cart', { method: 'DELETE' }),

  setCartBudget: (budget: number | null) =>
    request<CartState>('/api/cart/budget', {
      method: 'PUT',
      body: JSON.stringify({ budget }),
    }),

  previewOrder: (active_budget?: number) =>
    request<OrderPreview>('/api/orders/preview', {
      method: 'POST',
      body: JSON.stringify(active_budget ? { active_budget } : {}),
    }),

  confirmHighValue: (confirmationId: string) =>
    request<{ confirmation_id: string; high_value_approved: boolean }>(
      `/api/orders/confirm-high-value/${encodeURIComponent(confirmationId)}`,
      { method: 'POST' }
    ),

  placeOrder: (confirmation_id: string) =>
    request<OrderRecord>('/api/orders', {
      method: 'POST',
      body: JSON.stringify({ confirmation_id }),
    }),

  listOrders: () => request<{ orders: OrderRecord[] }>('/api/orders'),

  getOrder: (orderId: string) =>
    request<OrderRecord>(`/api/orders/${encodeURIComponent(orderId)}`),

  cancelOrder: (orderId: string, reason?: string) =>
    request<OrderRecord>(`/api/orders/${encodeURIComponent(orderId)}/cancel`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),

  recommendations: () =>
    request<{ meal_context: MealContext; favorites: FavoriteSuggestion[] }>('/api/recommendations'),

  listConversations: () =>
    request<{ conversations: ConversationSummary[] }>('/api/conversations'),

  getConversation: (conversationId: string) =>
    request<{
      id: string;
      title: string;
      awaiting_confirmation_stage: 'NONE' | 'CONFIRM_ORDER' | 'CONFIRM_HIGH_VALUE';
      pending_confirmation_id: string | null;
      messages: ChatMessage[];
    }>(`/api/conversations/${encodeURIComponent(conversationId)}`),

  deleteConversation: (conversationId: string) =>
    request<{ deleted: boolean }>(`/api/conversations/${encodeURIComponent(conversationId)}`, {
      method: 'DELETE',
    }),

  createEvalToken: (payload: {
    diet: string;
    allergens: string[];
    city: string;
    budget?: number;
  }) =>
    request<{ token: string }>('/api/eval/token', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
};

export interface StreamCallbacks {
  onConversation?: (data: { conversation_id: string; title: string }) => void;
  onToolStart?: (data: { name: string; args: Record<string, unknown> }) => void;
  onToolEnd?: (data: {
    name: string;
    args: Record<string, unknown>;
    ok: boolean;
    duration_ms: number;
    error?: { code: string; message: string } | null;
    result?: unknown;
  }) => void;
  onToken?: (text: string) => void;
  onError?: (err: { code: string; message: string }) => void;
  onDone?: (data: {
    conversation_id: string;
    message: string;
    tool_calls: ChatMessage['tool_calls'];
    ui_data: ChatMessage['ui_data'];
    awaiting_confirmation_stage: 'NONE' | 'CONFIRM_ORDER' | 'CONFIRM_HIGH_VALUE';
    pending_confirmation_id: string | null;
  }) => void;
}

export async function streamChat(
  payload: {
    message: string;
    conversation_id?: string | null;
    ui_action?: 'confirm_order' | 'confirm_high_value' | 'cancel_preview';
  },
  callbacks: StreamCallbacks
): Promise<void> {
  const token = getStoredToken();
  const res = await fetch(`${API_BASE}/api/chat/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify(payload),
  });

  if (!res.ok || !res.body) {
    throw new ApiError(res.status, 'STREAM_ERROR', `Chat stream failed (${res.status})`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const blocks = buffer.split('\n\n');
    buffer = blocks.pop() || '';

    for (const block of blocks) {
      if (!block.trim()) continue;
      let eventName = 'message';
      let dataStr = '';
      for (const line of block.split('\n')) {
        if (line.startsWith('event:')) eventName = line.slice(6).trim();
        else if (line.startsWith('data:')) dataStr += line.slice(5).trim();
      }
      if (!dataStr) continue;
      try {
        const parsed = JSON.parse(dataStr);
        if (eventName === 'conversation') callbacks.onConversation?.(parsed);
        else if (eventName === 'tool_start') callbacks.onToolStart?.(parsed);
        else if (eventName === 'tool_end') callbacks.onToolEnd?.(parsed);
        else if (eventName === 'token') callbacks.onToken?.(parsed.text || '');
        else if (eventName === 'error') callbacks.onError?.(parsed);
        else if (eventName === 'done') callbacks.onDone?.(parsed);
      } catch {
        // ignore malformed chunk
      }
    }
  }
}
