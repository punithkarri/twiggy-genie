import React, { useState } from 'react';
import { Check, Copy, KeyRound, Plug, Terminal } from 'lucide-react';
import { API_BASE, api } from '../services/api';

const REQUIRED_TOOLS = [
  ['search_restaurants', 'Search open restaurants & safe dishes by city, cuisine, diet, allergen, price, spice (0-5), ETA'],
  ['get_menu', 'Retrieve restaurant menu (e.g., R001) with per-dish safety metadata'],
  ['add_to_cart', 'Add a dish (e.g., D0001) enforcing diet, allergens, availability, quantity & single-restaurant rules'],
  ['view_cart', 'Inspect current cart, server-side total, active budget & confirmation status'],
  ['preview_order', 'Validate cart & issue single-use, expiring confirmation_id bound to cart fingerprint'],
  ['place_order', 'Atomically consume confirmation_id and place order (>₹2,000 requires second approval)'],
  ['track_order', 'Get live restart-safe status timeline for an order owned by the authenticated user'],
  ['cancel_order', 'Cancel an order if still in PLACED or ACCEPTED state'],
];

export function DeveloperPage() {
  const [copied, setCopied] = useState<string | null>(null);
  const [evalToken, setEvalToken] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  const mcpUrl = `${API_BASE}/mcp`;

  const copy = (label: string, text: string) => {
    navigator.clipboard.writeText(text);
    setCopied(label);
    setTimeout(() => setCopied(null), 1500);
  };

  const generateSampleEvalToken = async () => {
    setCreating(true);
    try {
      const res = await api.createEvalToken({
        diet: 'veg',
        allergens: ['peanuts'],
        city: 'Mumbai',
        budget: 500,
      });
      setEvalToken(res.token);
    } finally {
      setCreating(false);
    }
  };

  const configSnippet = JSON.stringify(
    {
      mcpServers: {
        'twiggy-genie': {
          url: mcpUrl,
          transport: 'streamable-http',
          headers: {
            Authorization: 'Bearer <YOUR_TOKEN>',
          },
        },
      },
    },
    null,
    2
  );

  const curlSnippet = `curl -X POST ${API_BASE}/api/eval/token \\
  -H "Content-Type: application/json" \\
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Mumbai","budget":500}'`;

  return (
    <div className="max-w-4xl mx-auto p-6 space-y-6">
      <div>
        <h2 className="text-xl font-bold text-neutral-900">MCP Developer Guide</h2>
        <p className="text-sm text-neutral-500">
          Connect any MCP-compatible client (MCP Inspector, Claude Desktop, Cursor, custom Python SDK client) directly to Twiggy Genie.
        </p>
      </div>

      <div className="rounded-2xl border border-neutral-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex items-center gap-2 text-sm font-bold text-neutral-900">
          <Plug className="h-4 w-4 text-brand-600" />
          Remote MCP Connection Details
        </div>

        <div className="grid sm:grid-cols-2 gap-3 text-xs">
          <div className="rounded-xl bg-neutral-50 border border-neutral-200 p-3">
            <p className="text-neutral-500 font-medium">Endpoint URL</p>
            <div className="mt-1 flex items-center justify-between gap-2">
              <code className="font-mono font-semibold text-neutral-900 truncate">{mcpUrl}</code>
              <button
                type="button"
                onClick={() => copy('url', mcpUrl)}
                className="text-brand-600 hover:text-brand-700"
              >
                {copied === 'url' ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
              </button>
            </div>
          </div>
          <div className="rounded-xl bg-neutral-50 border border-neutral-200 p-3">
            <p className="text-neutral-500 font-medium">Transport &amp; Auth</p>
            <p className="mt-1 font-mono font-semibold text-neutral-900">
              Streamable HTTP · Bearer JWT
            </p>
          </div>
        </div>

        <div>
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-xs font-semibold text-neutral-700">Client Configuration</span>
            <button
              type="button"
              onClick={() => copy('cfg', configSnippet)}
              className="inline-flex items-center gap-1 text-xs font-medium text-brand-600"
            >
              {copied === 'cfg' ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
              Copy JSON
            </button>
          </div>
          <pre className="rounded-xl bg-neutral-900 p-4 text-xs text-neutral-100 overflow-x-auto">
            {configSnippet}
          </pre>
        </div>
      </div>

      <div className="rounded-2xl border border-neutral-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-bold text-neutral-900">
            <KeyRound className="h-4 w-4 text-brand-600" />
            Evaluation Token Endpoint (Isolated User)
          </div>
          <button
            type="button"
            disabled={creating}
            onClick={generateSampleEvalToken}
            className="rounded-xl bg-brand-500 px-3 py-1.5 text-xs font-semibold text-white hover:bg-brand-600 disabled:opacity-50"
          >
            {creating ? 'Creating...' : 'Generate Fresh Eval Token'}
          </button>
        </div>
        <pre className="rounded-xl bg-neutral-900 p-4 text-xs text-neutral-100 overflow-x-auto">
          {curlSnippet}
        </pre>
        <p className="text-[11px] text-neutral-500">
          Allergen aliases like <code>"peanuts"</code> are automatically normalized to canonical <code>"peanut"</code> on the server.
        </p>
        {evalToken && (
          <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs space-y-1">
            <div className="flex items-center justify-between">
              <strong className="text-emerald-800">Fresh isolated bearer token (do not share):</strong>
              <button
                type="button"
                onClick={() => copy('tok', evalToken)}
                className="text-emerald-700 font-semibold"
              >
                {copied === 'tok' ? 'Copied!' : 'Copy'}
              </button>
            </div>
            <code className="block break-all font-mono text-[11px] text-emerald-900">{evalToken}</code>
          </div>
        )}
      </div>

      <div className="rounded-2xl border border-neutral-200 bg-white p-5 shadow-sm space-y-3">
        <div className="flex items-center gap-2 text-sm font-bold text-neutral-900">
          <Terminal className="h-4 w-4 text-brand-600" />
          Required 8 MCP Tools
        </div>
        <div className="divide-y divide-neutral-100">
          {REQUIRED_TOOLS.map(([name, desc]) => (
            <div key={name} className="py-2.5 flex flex-col sm:flex-row sm:items-center gap-1 sm:gap-4">
              <code className="font-mono text-xs font-bold text-brand-700 shrink-0 w-44">{name}</code>
              <span className="text-xs text-neutral-600">{desc}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
