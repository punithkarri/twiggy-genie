import React from 'react';
import { Flame, ShieldAlert, Sparkles } from 'lucide-react';

export function DietBadge({
  vegType,
  jainFriendly,
}: {
  vegType: 'veg' | 'egg' | 'nonveg';
  jainFriendly?: boolean;
}) {
  const colorMap = {
    veg: 'border-emerald-600 text-emerald-700 bg-emerald-50',
    egg: 'border-amber-500 text-amber-700 bg-amber-50',
    nonveg: 'border-rose-600 text-rose-700 bg-rose-50',
  };
  const dotMap = {
    veg: 'bg-emerald-600',
    egg: 'bg-amber-500',
    nonveg: 'bg-rose-600',
  };
  const labelMap = {
    veg: 'Veg',
    egg: 'Egg',
    nonveg: 'Non-Veg',
  };

  return (
    <span className="inline-flex items-center gap-1.5">
      <span
        className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium ${colorMap[vegType]}`}
      >
        <span className={`h-1.5 w-1.5 rounded-full ${dotMap[vegType]}`} />
        {labelMap[vegType]}
      </span>
      {jainFriendly && (
        <span className="inline-flex items-center gap-0.5 rounded-full border border-teal-200 bg-teal-50 px-2 py-0.5 text-[11px] font-medium text-teal-700">
          <Sparkles className="h-2.5 w-2.5" />
          Jain
        </span>
      )}
    </span>
  );
}

export function SpiceBadge({ level }: { level: number }) {
  if (level <= 0) {
    return (
      <span className="inline-flex items-center rounded-full bg-neutral-100 px-2 py-0.5 text-[11px] font-medium text-neutral-600">
        Mild (0/5)
      </span>
    );
  }
  const color =
    level >= 4
      ? 'bg-red-50 text-red-700 border-red-200'
      : level >= 3
      ? 'bg-orange-50 text-orange-700 border-orange-200'
      : 'bg-amber-50 text-amber-700 border-amber-200';
  return (
    <span
      className={`inline-flex items-center gap-0.5 rounded-full border px-2 py-0.5 text-[11px] font-medium ${color}`}
    >
      <Flame className="h-3 w-3" />
      {level}/5
    </span>
  );
}

export function AllergenPills({ allergens }: { allergens: string[] }) {
  if (!allergens || allergens.length === 0) {
    return (
      <span className="text-[11px] font-medium text-emerald-700">No listed allergens</span>
    );
  }
  return (
    <span className="inline-flex flex-wrap items-center gap-1">
      {allergens.map((a) => (
        <span
          key={a}
          className="inline-flex items-center gap-0.5 rounded bg-amber-50 px-1.5 py-0.5 text-[10px] font-medium text-amber-800 border border-amber-200"
        >
          <ShieldAlert className="h-2.5 w-2.5" />
          {a.replace('_', ' ')}
        </span>
      ))}
    </span>
  );
}
