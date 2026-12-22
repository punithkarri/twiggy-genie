import React, { useEffect, useRef, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import {
  Clock,
  Compass,
  LogOut,
  Menu,
  MessageSquare,
  Mic,
  MicOff,
  PackageCheck,
  Plus,
  Send,
  ShieldCheck,
  Sparkles,
  Terminal,
  Trash2,
  User as UserIcon,
  UtensilsCrossed,
  Volume2,
  VolumeX,
  X,
} from 'lucide-react';
import { useAuth } from './context/AuthContext';
import { api, streamChat } from './services/api';
import { CartSidebar } from './components/CartSidebar';
import { OrderPreviewCard } from './components/OrderPreviewCard';
import { OrderTimeline } from './components/OrderTimeline';
import { RestaurantCardsList } from './components/RestaurantCards';
import { ToolTracePanel } from './components/ToolTracePanel';
import { AuthPage } from './pages/AuthPage';
import { DeveloperPage } from './pages/DeveloperPage';
import { ExplorePage } from './pages/ExplorePage';
import { OrdersPage } from './pages/OrdersPage';
import { ProfilePage } from './pages/ProfilePage';
import type {
  CartState,
  ChatMessage,
  ConversationSummary,
  FavoriteSuggestion,
  MealContext,
  OrderPreview,
  ToolTrace,
} from './types';

type TabKey = 'chat' | 'explore' | 'orders' | 'profile' | 'developer';

const SUGGESTED_PROMPTS = [
  "Order something spicy under ₹300 that arrives in 30 minutes, no peanuts",
  'Bhai, ₹300 ke andar spicy veg khana chahiye, peanuts nahi hone chahiye',
  'Show me Jain-friendly gluten-free options',
  'I want prawn curry',
];

export default function App() {
  const { user, loading, logout } = useAuth();
  const [tab, setTab] = useState<TabKey>('chat');
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const [cart, setCart] = useState<CartState | null>(null);
  const [cartBusy, setCartBusy] = useState(false);
  const [addingDishId, setAddingDishId] = useState<string | null>(null);
  const [toast, setToast] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [geminiConfigured, setGeminiConfigured] = useState<boolean>(true);
  const [mealContext, setMealContext] = useState<MealContext | null>(null);
  const [favorites, setFavorites] = useState<FavoriteSuggestion[]>([]);
  const [manualPreview, setManualPreview] = useState<OrderPreview | null>(null);

  // Bonus: Voice ordering (STT + TTS with graceful fallback)
  const [listening, setListening] = useState(false);
  const [ttsEnabled, setTtsEnabled] = useState(false);
  const recognitionRef = useRef<any>(null);
  const speechSupported =
    typeof window !== 'undefined' &&
    Boolean((window as any).SpeechRecognition || (window as any).webkitSpeechRecognition);

  const chatEndRef = useRef<HTMLDivElement>(null);

  const showToast = (type: 'ok' | 'err', text: string) => {
    setToast({ type, text });
    setTimeout(() => setToast(null), 4000);
  };

  const refreshCart = async () => {
    try {
      const c = await api.getCart();
      setCart(c);
    } catch {
      // ignore if logged out
    }
  };

  const refreshConversations = async () => {
    try {
      const res = await api.listConversations();
      setConversations(res.conversations);
    } catch {
      // ignore
    }
  };

  const refreshRecommendations = async () => {
    try {
      const res = await api.recommendations();
      setMealContext(res.meal_context);
      setFavorites(res.favorites);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    if (!user) return;
    api.health().then((h) => setGeminiConfigured(h.gemini_configured)).catch(() => {});
    refreshCart();
    refreshConversations();
    refreshRecommendations();
  }, [user]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  const speak = (text: string) => {
    if (!ttsEnabled || typeof window === 'undefined' || !('speechSynthesis' in window)) return;
    try {
      window.speechSynthesis.cancel();
      const plain = text.replace(/[#*`]/g, '').slice(0, 400);
      const utter = new SpeechSynthesisUtterance(plain);
      utter.lang = 'en-IN';
      window.speechSynthesis.speak(utter);
    } catch {
      // ignore TTS failure
    }
  };

  const toggleVoice = () => {
    if (!speechSupported) {
      showToast('err', 'Voice input is not supported in this browser. Please type your order.');
      return;
    }
    if (listening) {
      recognitionRef.current?.stop();
      setListening(false);
      return;
    }
    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    const rec = new SpeechRec();
    rec.lang = 'en-IN';
    rec.interimResults = false;
    rec.maxAlternatives = 1;
    rec.onresult = (event: any) => {
      const transcript = event.results?.[0]?.[0]?.transcript || '';
      if (transcript) {
        setInput((prev) => (prev ? `${prev} ${transcript}` : transcript));
      }
      setListening(false);
    };
    rec.onerror = () => {
      setListening(false);
      showToast('err', 'Could not capture voice audio. Try typing instead.');
    };
    rec.onend = () => setListening(false);
    recognitionRef.current = rec;
    setListening(true);
    rec.start();
  };

  const loadConversation = async (convId: string) => {
    try {
      const data = await api.getConversation(convId);
      setActiveConvId(data.id);
      setMessages(data.messages);
      setManualPreview(null);
      setTab('chat');
      setMobileNavOpen(false);
    } catch (err: any) {
      showToast('err', err?.message || 'Could not load conversation');
    }
  };

  const startNewChat = () => {
    setActiveConvId(null);
    setMessages([]);
    setManualPreview(null);
    setTab('chat');
    setMobileNavOpen(false);
  };

  const deleteConv = async (convId: string) => {
    await api.deleteConversation(convId);
    if (activeConvId === convId) startNewChat();
    refreshConversations();
  };

  const sendMessage = async (
    textToSend: string,
    uiAction?: 'confirm_order' | 'confirm_high_value' | 'cancel_preview'
  ) => {
    const trimmed = textToSend.trim();
    if (!trimmed || sending) return;
    setTab('chat');
    setSending(true);
    setInput('');
    setManualPreview(null);

    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: 'user',
      content: trimmed,
    };
    const botId = `a-${Date.now()}`;
    const botMsg: ChatMessage = {
      id: botId,
      role: 'assistant',
      content: '',
      tool_calls: [],
      ui_data: {},
      streaming: true,
    };

    setMessages((prev) => [...prev, userMsg, botMsg]);

    try {
      await streamChat(
        {
          message: trimmed,
          conversation_id: activeConvId,
          ui_action: uiAction,
        },
        {
          onConversation: (d) => setActiveConvId(d.conversation_id),
          onToolStart: (d) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === botId
                  ? {
                      ...m,
                      tool_calls: [
                        ...(m.tool_calls || []),
                        { name: d.name, args: d.args, status: 'running' },
                      ],
                    }
                  : m
              )
            );
          },
          onToolEnd: (d) => {
            setMessages((prev) =>
              prev.map((m) => {
                if (m.id !== botId) return m;
                const next = [...(m.tool_calls || [])];
                const idx = next.findIndex((t) => t.name === d.name && t.status === 'running');
                const updated: ToolTrace = {
                  name: d.name,
                  args: d.args,
                  status: d.ok ? 'ok' : 'error',
                  ok: d.ok,
                  duration_ms: d.duration_ms,
                  error: d.error,
                };
                if (idx >= 0) next[idx] = updated;
                else next.push(updated);
                return { ...m, tool_calls: next };
              })
            );
            if (
              d.ok &&
              ['add_to_cart', 'update_cart_item', 'remove_from_cart', 'clear_cart', 'place_order', 'set_order_budget'].includes(d.name)
            ) {
              refreshCart();
            }
          },
          onToken: (chunk) => {
            setMessages((prev) =>
              prev.map((m) => (m.id === botId ? { ...m, content: m.content + chunk } : m))
            );
          },
          onError: (err) => {
            setMessages((prev) =>
              prev.map((m) => (m.id === botId ? { ...m, error: err.message } : m))
            );
          },
          onDone: (d) => {
            setActiveConvId(d.conversation_id);
            setMessages((prev) =>
              prev.map((m) =>
                m.id === botId
                  ? {
                      ...m,
                      content: d.message,
                      tool_calls: d.tool_calls || m.tool_calls,
                      ui_data: d.ui_data || {},
                      streaming: false,
                    }
                  : m
              )
            );
            speak(d.message);
            refreshCart();
            refreshConversations();
            refreshRecommendations();
          },
        }
      );
    } catch (err: any) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === botId
            ? {
                ...m,
                content: err?.message || 'Connection error',
                error: err?.message,
                streaming: false,
              }
            : m
        )
      );
    } finally {
      setSending(false);
    }
  };

  // Direct cart actions (same backend guardrails as MCP!)
  const handleAddDish = async (dishId: string) => {
    setAddingDishId(dishId);
    try {
      const updated = await api.addToCart(dishId, 1, false);
      setCart(updated);
      setManualPreview(null);
      showToast('ok', `Added ${dishId} to cart`);
    } catch (err: any) {
      if (err?.code === 'DIFFERENT_RESTAURANT_IN_CART') {
        const confirmSwitch = window.confirm(
          `${err.message}\n\nClick OK to replace your current cart.`
        );
        if (confirmSwitch) {
          try {
            const updated = await api.addToCart(dishId, 1, true);
            setCart(updated);
            showToast('ok', 'Switched restaurant and added dish.');
          } catch (e2: any) {
            showToast('err', e2?.message || 'Could not switch restaurant');
          }
        }
      } else {
        showToast('err', err?.message || 'Cannot add dish');
      }
    } finally {
      setAddingDishId(null);
    }
  };

  const handleUpdateQty = async (dishId: string, qty: number) => {
    setCartBusy(true);
    try {
      const updated = await api.updateCartItem(dishId, qty);
      setCart(updated);
      setManualPreview(null);
    } catch (err: any) {
      showToast('err', err?.message || 'Could not update quantity');
    } finally {
      setCartBusy(false);
    }
  };

  const handleRemove = async (dishId: string) => {
    setCartBusy(true);
    try {
      const updated = await api.removeCartItem(dishId);
      setCart(updated);
      setManualPreview(null);
    } catch (err: any) {
      showToast('err', err?.message || 'Could not remove item');
    } finally {
      setCartBusy(false);
    }
  };

  const handleClear = async () => {
    setCartBusy(true);
    try {
      const updated = await api.clearCart();
      setCart(updated);
      setManualPreview(null);
    } finally {
      setCartBusy(false);
    }
  };

  const handleManualPreview = async () => {
    setCartBusy(true);
    try {
      const p = await api.previewOrder();
      setManualPreview(p);
      setTab('chat');
      refreshCart();
    } catch (err: any) {
      showToast('err', err?.message || 'Order preview failed');
    } finally {
      setCartBusy(false);
    }
  };

  const handleManualConfirm = async (confirmationId: string, highValue = false) => {
    setCartBusy(true);
    try {
      if (highValue) {
        await api.confirmHighValue(confirmationId);
      }
      const order = await api.placeOrder(confirmationId);
      setManualPreview(null);
      await refreshCart();
      await refreshRecommendations();
      showToast('ok', `Order ${order.order_id} placed!`);
      setTab('orders');
    } catch (err: any) {
      showToast('err', err?.message || 'Could not place order');
    } finally {
      setCartBusy(false);
    }
  };

  if (loading) {
    return (
      <div className="flex h-screen items-center justify-center bg-neutral-50 text-sm text-neutral-500">
        Loading Twiggy Genie...
      </div>
    );
  }

  if (!user) {
    return <AuthPage />;
  }

  const navItems: { key: TabKey; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
    { key: 'chat', label: 'Genie Chat', icon: MessageSquare },
    { key: 'explore', label: 'Explore', icon: Compass },
    { key: 'orders', label: 'Orders', icon: PackageCheck },
    { key: 'profile', label: 'Profile', icon: UserIcon },
    { key: 'developer', label: 'MCP Guide', icon: Terminal },
  ];

  return (
    <div className="flex h-screen overflow-hidden bg-neutral-50">
      {/* Toast */}
      {toast && (
        <div
          className={`fixed top-4 right-4 z-[60] rounded-xl px-4 py-2.5 text-xs font-semibold shadow-lg border ${
            toast.type === 'ok'
              ? 'bg-emerald-600 text-white border-emerald-500'
              : 'bg-rose-600 text-white border-rose-500'
          }`}
        >
          {toast.text}
        </div>
      )}

      {/* Left sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 flex flex-col border-r border-neutral-200 bg-white transition-transform lg:static lg:translate-x-0 ${
          mobileNavOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between px-4 py-3.5 border-b border-neutral-200">
          <div className="flex items-center gap-2">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-500 text-white shadow-sm">
              <UtensilsCrossed className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-sm font-extrabold text-neutral-900 leading-tight">Twiggy Genie</h1>
              <p className="text-[10px] font-medium text-brand-600">MCP Food Assistant</p>
            </div>
          </div>
          <button
            type="button"
            className="lg:hidden p-1 text-neutral-500"
            onClick={() => setMobileNavOpen(false)}
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="p-3 space-y-1">
          {navItems.map(({ key, label, icon: Icon }) => (
            <button
              key={key}
              type="button"
              onClick={() => {
                setTab(key);
                setMobileNavOpen(false);
              }}
              className={`flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-xs font-semibold transition-colors ${
                tab === key
                  ? 'bg-brand-50 text-brand-700'
                  : 'text-neutral-600 hover:bg-neutral-100'
              }`}
            >
              <Icon className="h-4 w-4" />
              {label}
            </button>
          ))}
        </nav>

        <div className="px-3 pt-2 pb-1">
          <button
            type="button"
            onClick={startNewChat}
            className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-brand-200 bg-brand-50 py-2 text-xs font-bold text-brand-700 hover:bg-brand-100 transition-colors"
          >
            <Plus className="h-3.5 w-3.5" />
            New Chat
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-3 py-2 space-y-1">
          <p className="px-2 pb-1 text-[10px] font-bold uppercase tracking-wider text-neutral-400">
            Recent Chats
          </p>
          {conversations.length === 0 ? (
            <p className="px-2 text-[11px] text-neutral-400">No conversations yet.</p>
          ) : (
            conversations.map((c) => (
              <div
                key={c.id}
                className={`group flex items-center justify-between rounded-lg px-2.5 py-1.5 text-xs cursor-pointer ${
                  activeConvId === c.id
                    ? 'bg-neutral-100 font-semibold text-neutral-900'
                    : 'text-neutral-600 hover:bg-neutral-50'
                }`}
                onClick={() => loadConversation(c.id)}
              >
                <span className="truncate">{c.title}</span>
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    deleteConv(c.id);
                  }}
                  className="opacity-0 group-hover:opacity-100 text-neutral-400 hover:text-rose-600 p-0.5"
                >
                  <Trash2 className="h-3 w-3" />
                </button>
              </div>
            ))
          )}
        </div>

        <div className="border-t border-neutral-200 p-3 space-y-2">
          <div className="rounded-xl bg-neutral-50 px-3 py-2 text-[11px]">
            <p className="font-bold text-neutral-800 truncate">{user.full_name}</p>
            <p className="text-neutral-500">
              {user.city} · <span className="capitalize font-semibold text-emerald-700">{user.diet}</span>
              {user.default_budget ? ` · ₹${user.default_budget}` : ''}
            </p>
            {user.allergens.length > 0 && (
              <p className="text-rose-600 font-medium truncate">
                No: {user.allergens.join(', ')}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={logout}
            className="flex w-full items-center justify-center gap-1.5 rounded-lg py-1.5 text-xs font-semibold text-neutral-600 hover:bg-neutral-100"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Center workspace */}
      <main className="flex-1 flex flex-col min-w-0">
        {/* Top bar */}
        <header className="flex items-center justify-between border-b border-neutral-200 bg-white px-4 py-2.5">
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              className="lg:hidden rounded-lg p-1.5 text-neutral-600 hover:bg-neutral-100"
              onClick={() => setMobileNavOpen(true)}
            >
              <Menu className="h-5 w-5" />
            </button>
            <span className="text-sm font-bold text-neutral-900">
              {navItems.find((n) => n.key === tab)?.label}
            </span>
            {mealContext && (
              <span className="hidden sm:inline-flex items-center gap-1 rounded-full bg-brand-50 px-2.5 py-0.5 text-[11px] font-medium text-brand-700 border border-brand-100">
                <Clock className="h-3 w-3" />
                {mealContext.meal_window} ({mealContext.ist_time})
              </span>
            )}
          </div>

          <div className="flex items-center gap-2">
            <span className="hidden md:inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-700 border border-emerald-200">
              <ShieldCheck className="h-3 w-3" />
              Guardrails Active
            </span>
            <button
              type="button"
              onClick={() => setTtsEnabled((v) => !v)}
              title="Toggle voice read-aloud (TTS)"
              className={`rounded-lg p-1.5 border text-xs ${
                ttsEnabled
                  ? 'border-brand-300 bg-brand-50 text-brand-700'
                  : 'border-neutral-200 text-neutral-500 hover:bg-neutral-100'
              }`}
            >
              {ttsEnabled ? <Volume2 className="h-4 w-4" /> : <VolumeX className="h-4 w-4" />}
            </button>
          </div>
        </header>

        {/* Body */}
        <div className="flex-1 overflow-y-auto">
          {tab === 'chat' && (
            <div className="flex flex-col h-full">
              {!geminiConfigured && (
                <div className="mx-4 mt-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-900">
                  <strong>Gemini API key not configured yet.</strong> Set <code>GEMINI_API_KEY</code> in{' '}
                  <code>.env</code> to enable live conversational AI ordering. You can already explore restaurants,
                  manage the cart, preview &amp; place orders, track live status, and connect external MCP clients at{' '}
                  <code>/mcp</code>.
                </div>
              )}

              <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5 max-w-4xl w-full mx-auto">
                {messages.length === 0 && !manualPreview ? (
                  <div className="py-8 space-y-6">
                    <div className="text-center space-y-2">
                      <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-500 text-white shadow-md">
                        <Sparkles className="h-7 w-7" />
                      </div>
                      <h2 className="text-2xl font-extrabold text-neutral-900">
                        What are you craving, {user.full_name.split(' ')[0]}?
                      </h2>
                      <p className="text-sm text-neutral-500 max-w-md mx-auto">
                        {mealContext
                          ? `It's ${mealContext.meal_window.toLowerCase()} time — try ${mealContext.suggestion_hint}.`
                          : 'Order safely in English or Hinglish with real MCP tool execution.'}
                      </p>
                    </div>

                    <div className="grid sm:grid-cols-2 gap-2.5 max-w-2xl mx-auto">
                      {SUGGESTED_PROMPTS.map((p) => (
                        <button
                          key={p}
                          type="button"
                          onClick={() => sendMessage(p)}
                          className="rounded-2xl border border-neutral-200 bg-white px-4 py-3 text-left text-xs font-medium text-neutral-700 hover:border-brand-300 hover:bg-brand-50/40 shadow-sm transition-all"
                        >
                          “{p}”
                        </button>
                      ))}
                    </div>

                    {favorites.length > 0 && (
                      <div className="max-w-2xl mx-auto pt-2 space-y-2">
                        <p className="text-xs font-bold text-neutral-500 uppercase tracking-wider">
                          Order Again (Safety-Verified)
                        </p>
                        <div className="flex flex-wrap gap-2">
                          {favorites.map((fav) => (
                            <button
                              key={fav.dish_id}
                              type="button"
                              onClick={() => handleAddDish(fav.dish_id)}
                              className="rounded-full border border-neutral-200 bg-white px-3 py-1.5 text-xs font-semibold text-neutral-700 hover:border-brand-400"
                            >
                              + {fav.dish_name} (₹{fav.price.toFixed(0)})
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                ) : (
                  messages.map((m) => (
                    <div
                      key={m.id}
                      className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
                    >
                      <div
                        className={`max-w-[92%] sm:max-w-[85%] ${
                          m.role === 'user'
                            ? 'rounded-2xl rounded-br-sm bg-brand-500 px-4 py-2.5 text-sm text-white shadow-sm'
                            : 'w-full'
                        }`}
                      >
                        {m.role === 'user' ? (
                          m.content
                        ) : (
                          <div className="space-y-1">
                            {m.tool_calls && m.tool_calls.length > 0 && (
                              <ToolTracePanel traces={m.tool_calls} />
                            )}
                            <div className="rounded-2xl border border-neutral-200 bg-white px-4 py-3 text-sm text-neutral-800 shadow-sm space-y-2 leading-relaxed">
                              {m.content ? (
                                <ReactMarkdown
                                  components={{
                                    h1: ({ children }) => <h1 className="text-base font-extrabold text-neutral-900 mt-2 mb-1">{children}</h1>,
                                    h2: ({ children }) => <h2 className="text-sm font-bold text-neutral-900 mt-2 mb-1">{children}</h2>,
                                    h3: ({ children }) => <h3 className="text-sm font-semibold text-neutral-900 mt-1.5 mb-0.5">{children}</h3>,
                                    p: ({ children }) => <p className="mb-1.5 last:mb-0 whitespace-pre-wrap">{children}</p>,
                                    ul: ({ children }) => <ul className="list-disc pl-5 my-1.5 space-y-1">{children}</ul>,
                                    ol: ({ children }) => <ol className="list-decimal pl-5 my-1.5 space-y-1">{children}</ol>,
                                    li: ({ children }) => <li className="leading-snug">{children}</li>,
                                    strong: ({ children }) => <strong className="font-bold text-neutral-900">{children}</strong>,
                                    em: ({ children }) => <em className="italic text-neutral-700">{children}</em>,
                                    code: ({ children }) => (
                                      <code className="rounded bg-neutral-100 px-1.5 py-0.5 font-mono text-xs text-brand-700">
                                        {children}
                                      </code>
                                    ),
                                    pre: ({ children }) => (
                                      <pre className="overflow-x-auto rounded-xl bg-neutral-900 p-3 text-xs text-neutral-100 my-2">
                                        {children}
                                      </pre>
                                    ),
                                    blockquote: ({ children }) => (
                                      <blockquote className="border-l-4 border-brand-300 bg-brand-50/50 pl-3 py-1 my-2 text-neutral-700 italic">
                                        {children}
                                      </blockquote>
                                    ),
                                    hr: () => <hr className="my-2 border-neutral-200" />,
                                  }}
                                >
                                  {m.content}
                                </ReactMarkdown>
                              ) : m.streaming ? (
                                <span className="text-neutral-400 animate-pulse">
                                  Genie is thinking...
                                </span>
                              ) : null}
                            </div>
                            {m.ui_data?.restaurants && (
                              <RestaurantCardsList
                                restaurants={m.ui_data.restaurants}
                                onAddDish={handleAddDish}
                                addingId={addingDishId}
                              />
                            )}
                            {m.ui_data?.preview && (
                              <OrderPreviewCard
                                preview={m.ui_data.preview}
                                busy={sending}
                                resolved={
                                  !cart?.has_valid_confirmation ||
                                  cart.active_confirmation_id !== m.ui_data.preview.confirmation_id
                                }
                                onConfirm={() => sendMessage('Yes, confirm and place the order.', 'confirm_order')}
                                onConfirmHighValue={() =>
                                  sendMessage(
                                    'Yes, I explicitly approve this high-value order above ₹2,000.',
                                    'confirm_high_value'
                                  )
                                }
                                onCancel={() => sendMessage('Cancel preview', 'cancel_preview')}
                              />
                            )}
                            {m.ui_data?.order && (
                              <div className="mt-2">
                                <OrderTimeline order={m.ui_data.order} />
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    </div>
                  ))
                )}

                {manualPreview && (
                  <OrderPreviewCard
                    preview={manualPreview}
                    busy={cartBusy}
                    onConfirm={(cid) => handleManualConfirm(cid, false)}
                    onConfirmHighValue={(cid) => handleManualConfirm(cid, true)}
                    onCancel={() => setManualPreview(null)}
                  />
                )}

                <div ref={chatEndRef} />
              </div>

              {/* Input bar */}
              <div className="border-t border-neutral-200 bg-white p-3 sm:p-4">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    sendMessage(input);
                  }}
                  className="max-w-4xl mx-auto flex items-center gap-2"
                >
                  <button
                    type="button"
                    onClick={toggleVoice}
                    title={speechSupported ? 'Voice order (STT)' : 'Voice not supported'}
                    className={`rounded-xl p-2.5 border transition-colors ${
                      listening
                        ? 'border-rose-400 bg-rose-50 text-rose-600 animate-pulse'
                        : 'border-neutral-200 bg-neutral-50 text-neutral-600 hover:bg-neutral-100'
                    }`}
                  >
                    {listening ? <MicOff className="h-4.5 w-4.5" /> : <Mic className="h-4.5 w-4.5" />}
                  </button>
                  <input
                    type="text"
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    disabled={sending}
                    placeholder="Ask in English or Hinglish... e.g. 'spicy veg under ₹300, no peanuts'"
                    className="flex-1 rounded-xl border border-neutral-300 px-4 py-2.5 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
                  />
                  <button
                    type="submit"
                    disabled={sending || !input.trim()}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-brand-500 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-brand-600 disabled:opacity-50 transition-colors"
                  >
                    <Send className="h-4 w-4" />
                    <span className="hidden sm:inline">Send</span>
                  </button>
                </form>
              </div>
            </div>
          )}

          {tab === 'explore' && <ExplorePage onAddDish={handleAddDish} addingId={addingDishId} />}
          {tab === 'orders' && <OrdersPage />}
          {tab === 'profile' && <ProfilePage />}
          {tab === 'developer' && <DeveloperPage />}
        </div>
      </main>

      {/* Right live cart sidebar (desktop) */}
      <div className="hidden xl:block w-80 shrink-0">
        <CartSidebar
          cart={cart}
          busy={cartBusy}
          onUpdateQty={handleUpdateQty}
          onRemove={handleRemove}
          onClear={handleClear}
          onPreview={handleManualPreview}
        />
      </div>
    </div>
  );
}
