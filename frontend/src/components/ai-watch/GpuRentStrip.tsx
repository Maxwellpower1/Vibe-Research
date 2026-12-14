import { usePolling } from "@/hooks/usePolling";
import { api, type GpuSeries } from "@/lib/api";

function Spark({ series }: { series: GpuSeries }) {
  const pts = series.points || [];
  const prices = pts.map((p) => p[1]).filter((n) => Number.isFinite(n));
  const lo = prices.length ? Math.min(...prices) : 0;
  const hi = prices.length ? Math.max(...prices) : 1;
  const span = hi - lo || 1;
  const d = pts.map((p, i) => {
    const x = pts.length <= 1 ? 0 : (i / (pts.length - 1)) * 120;
    const y = 32 - ((p[1] - lo) / span) * 28;
    return `${i === 0 ? "M" : "L"}${x.toFixed(1)} ${y.toFixed(1)}`;
  }).join(" ");
  return (
    <div className="min-w-0 flex-1 px-3 py-2">
      <div className="flex items-baseline justify-between gap-2">
        <span className="truncate text-[12px] text-slate-200">{series.gpu}</span>
        <span className="font-mono text-[13px] tabular-nums text-[#ffcc00]">
          {series.latest != null ? `$${series.latest.toFixed(2)}` : "—"}
        </span>
      </div>
      {d ? (
        <svg viewBox="0 0 120 36" className="mt-1 h-9 w-full" aria-hidden>
          <path d={d} fill="none" stroke="#5b9cff" strokeWidth="1.4" />
        </svg>
      ) : (
        <p className="mt-2 text-[11px] text-slate-500">{series.error || "暂无序列"}</p>
      )}
    </div>
  );
}

export function GpuRentStrip() {
  const poll = usePolling(() => api.gpuRent(), 3_600_000, [], true);
  const series = poll.data?.series ?? [];
  return (
    <section className="shrink-0 border-b border-[#2a2a2a] bg-[#101010]">
      <div className="flex items-center justify-between px-3 pt-1.5">
        <p className="text-[11px] text-slate-400">GPU 租金 · 近一年 · {poll.data?.source || "500.farm"}</p>
        {poll.error && !poll.data && <p className="text-[11px] text-red-400">{poll.error}</p>}
      </div>
      <div className="flex flex-col sm:flex-row sm:divide-x sm:divide-[#2a2a2a]">
        {series.length ? series.map((s) => <Spark key={s.gpu} series={s} />) : (
          <p className="px-3 py-3 text-[12px] text-slate-500">{poll.error ? "" : "拉 GPU 租金…"}</p>
        )}
      </div>
      {poll.data?.note && <p className="px-3 pb-1.5 text-[10px] leading-snug text-slate-600">{poll.data.note}</p>}
    </section>
  );
}
