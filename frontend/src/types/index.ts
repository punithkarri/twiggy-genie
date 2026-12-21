export type DietType = 'veg' | 'jain' | 'eggetarian' | 'nonveg';

export interface UserProfile {
  user_id: string;
  email: string;
  is_eval: boolean;
  full_name: string;
  address: string;
  city: string;
  lat: number | null;
  lng: number | null;
  diet: DietType;
  allergens: string[];
  default_budget: number | null;
  updated_at: string | null;
}

export interface DishSummary {
  id: string;
  restaurant_id?: string;
  restaurant_name?: string;
  name: string;
  veg_type: 'veg' | 'egg' | 'nonveg';
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  price: number;
  prep_minutes: number;
  estimated_eta_minutes: number;
  eta_source?: string;
  rating: number;
  is_available?: boolean;
  is_safe?: boolean;
  safety_reasons?: string[];
}

export interface RestaurantCard {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  rating: number;
  open_hours: string;
  is_open: boolean;
  price_band: number;
  distance_km: number;
  estimated_eta_minutes: number;
  eta_source: string;
  matching_dish_count: number;
  sample_dishes: DishSummary[];
}

export interface CartItem {
  id: string;
  dish_id: string;
  name: string;
  veg_type: 'veg' | 'egg' | 'nonveg';
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  quantity: number;
  unit_price: number;
  line_total: number;
  prep_minutes: number;
}

export interface CartState {
  cart_id: string;
  cart_version: number;
  restaurant: {
    id: string;
    name: string;
    city: string;
    cuisine: string;
    is_open: boolean;
    open_hours: string;
    rating: number;
  } | null;
  items: CartItem[];
  item_count: number;
  subtotal: number;
  delivery_fee: number;
  tax_amount: number;
  total_amount: number;
  pricing_note: string | null;
  active_budget: number | null;
  budget_source: string | null;
  budget_remaining: number | null;
  estimated_eta_minutes: number | null;
  eta_source: string | null;
  requires_high_value_approval: boolean;
  has_valid_confirmation: boolean;
  active_confirmation_id: string | null;
}

export interface OrderPreview {
  confirmation_id: string;
  status: string;
  expires_at: string;
  ttl_seconds: number;
  restaurant: { id: string; name: string; city: string; cuisine: string };
  items: {
    dish_id: string;
    name: string;
    quantity: number;
    unit_price: number;
    line_total: number;
  }[];
  subtotal: number;
  delivery_fee: number;
  tax_amount: number;
  total_amount: number;
  active_budget: number | null;
  delivery_address: string;
  delivery_city: string;
  estimated_eta_minutes: number;
  eta_source: string;
  requires_high_value_approval: boolean;
  high_value_threshold: number;
  high_value_approved: boolean;
  next_step: string;
}

export interface OrderEvent {
  status: string;
  note: string;
  occurred_at: string;
}

export interface OrderRecord {
  order_id: string;
  status: 'PLACED' | 'ACCEPTED' | 'PREPARING' | 'OUT_FOR_DELIVERY' | 'DELIVERED' | 'CANCELLED';
  can_cancel: boolean;
  restaurant: { id: string; name: string; city?: string; cuisine?: string };
  items: {
    dish_id: string;
    name: string;
    quantity: number;
    unit_price: number;
    line_total: number;
  }[];
  subtotal: number;
  delivery_fee: number;
  tax_amount: number;
  total_amount: number;
  delivery_address: string;
  delivery_city: string;
  estimated_eta_minutes: number;
  placed_at: string;
  cancelled_at: string | null;
  cancel_reason: string | null;
  events: OrderEvent[];
}

export interface ToolTrace {
  name: string;
  args?: Record<string, unknown>;
  status?: 'running' | 'ok' | 'error';
  ok?: boolean;
  duration_ms?: number;
  error?: { code: string; message: string } | null;
}

export interface ChatUIData {
  restaurants?: RestaurantCard[];
  safe_alternatives?: {
    restaurant_id: string;
    restaurant_name: string;
    cuisine: string;
    rating: number;
    estimated_eta_minutes: number;
    sample_dishes: DishSummary[];
  }[];
  menu?: {
    restaurant: { id: string; name: string; city: string; cuisine: string; is_open: boolean; rating: number; estimated_eta_minutes: number };
    dishes: DishSummary[];
    filtered_out_count: number;
  };
  cart?: CartState;
  preview?: OrderPreview;
  order?: OrderRecord;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  tool_calls?: ToolTrace[];
  ui_data?: ChatUIData;
  streaming?: boolean;
  error?: string;
  created_at?: string;
}

export interface ConversationSummary {
  id: string;
  title: string;
  awaiting_confirmation_stage: 'NONE' | 'CONFIRM_ORDER' | 'CONFIRM_HIGH_VALUE';
  pending_confirmation_id: string | null;
  updated_at: string | null;
}

export interface MealContext {
  ist_time: string;
  meal_window: string;
  suggestion_hint: string;
}

export interface FavoriteSuggestion {
  dish_id: string;
  dish_name: string;
  restaurant_id: string;
  restaurant_name: string;
  cuisine: string;
  price: number;
  order_count: number;
}

export interface MetaInfo {
  cities: string[];
  cuisines: string[];
  diets: DietType[];
  allergens: string[];
  meal_context: MealContext;
  pricing: { delivery_fee: number; tax_rate: number; high_value_threshold: number; note: string };
  mcp: {
    endpoint: string;
    transport: string;
    auth: string;
    required_tools: string[];
    helper_tools: string[];
  };
}
