import { KlineLink } from "@/components/cockpit/QuoteLine";
import { usePolling } from "@/hooks/usePolling";
import { api, type IpoCalendarItem } from "@/lib/api";

function day(value: string | null): string {
  if (!value) return "未定";
  return value.length >= 10 ? value.slice(5) : value;
}

function price(value: number | null): string {
  if (value == null) return "未定";
  return `${value}元`;
}

function Row({ it }: { it: IpoCalendarItem }) {
  return (
    <KlineLink
      code={it.ticker}
      className="block border-b border-[#2a2a2a] px-2 py-1.5 hover:bg-white/[0.03]"
    >
      <div className="flex items-baseline gap-2">
        <span className="shrink-0 text-[10px] text-primary">{it.status}</span>
        <span className="min-w-0 truncate text-[13px] font-semibold text-slate-100">{it.name}</span>
        <span className="ml-auto shrink-0 font-mono text-[11px] tabular-nums text-slate-500">{it.ticker}</span>
      </div>
      <p className="mt-0.5 truncate font-mono text-[11px] text-slate-400">
        {it.market} · 申购 {day(it.subscription_date)} · {it.subscription_code || "—"} · 发行价 {price(it.issue_price)} · 上市 {day(it.listing_date)}
      </p>
    </KlineLink>
  );
}

/** Shown only while the 打新 chip is selected. 300s, not the quote hub. */
export function IpoCalendarPanel() {
  const { data, error } = usePolling(() => api.ipoCalendar(), 300_000);
  return (
    <div className="flex h-full min-h-0 flex-col">
      {error && <p className="px-2 py-4 text-center text-[12px] text-rose-400/80">{error}</p>}
      {!data && !error && <p className="py-6 text-center text-[12px] text-slate-600">加载中…</p>}
      {data && !data.items.length && (
        <p className="py-6 text-center text-[12px] text-slate-600">今天没有打新</p>
      )}
      <div className="min-h-0 flex-1 overflow-auto">
        {(data?.items ?? []).map((it) => (
          <Row key={`${it.status}-${it.thscode || it.ticker}`} it={it} />
        ))}
      </div>
    </div>
  );
}
