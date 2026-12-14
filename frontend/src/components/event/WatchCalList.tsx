import { Link } from "react-router-dom";
import { usePolling } from "@/hooks/usePolling";
import { api } from "@/lib/api";
import { useWatchCodes } from "@/lib/watchlist";

const KIND: Record<string, string> = { earnings: "财报", lockup: "解禁", exdiv: "除权" };

export function WatchCalList() {
  const codes = useWatchCodes();
  const poll = usePolling(
    () => (codes.length ? api.watchCalendar(codes) : Promise.resolve({ items: [], codes: [], today: "" })),
    300_000,
    [codes.join(",")],
    codes.length > 0,
  );
  if (!codes.length) {
    return <p className="px-2 py-6 text-center text-[13px] text-slate-500">自选是空的，在 A 股页加上再看。</p>;
  }
  if (poll.error && !poll.data) {
    return <p className="px-2 py-6 text-center text-[13px] text-destructive">{poll.error}</p>;
  }
  const items = poll.data?.items ?? [];
  if (!poll.data) {
    return <p className="px-2 py-6 text-center text-[13px] text-slate-500">拉自选日程…</p>;
  }
  if (!items.length) {
    return <p className="px-2 py-6 text-center text-[13px] text-slate-500">自选里没有即将到来的财报预约、解禁或除权。</p>;
  }
  return (
    <ul className="h-full overflow-y-auto px-2 py-1.5">
      {items.map((it, i) => (
        <li key={`${it.date}-${it.code}-${it.kind}-${i}`} className="border-b border-[#2a2a2a] py-1.5 text-[13px]">
          <span className="mr-2 font-mono text-slate-400">{it.date.slice(5)}</span>
          <span className="mr-2 text-[#ffcc00]">{KIND[it.kind] || it.kind}</span>
          <Link className="mr-2 text-slate-100 hover:text-primary" to={`/a-share?code=${it.code}`}>{it.name || it.code}</Link>
          <span className="text-slate-400">{it.text}</span>
        </li>
      ))}
    </ul>
  );
}
