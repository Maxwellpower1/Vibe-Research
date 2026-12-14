import { ExternalLink } from "lucide-react";
import type { EventNoticeBoard } from "@/lib/api";
import { cn } from "@/lib/utils";

const EX: Record<string, string> = {
  SHFE: "上期",
  INE: "能源",
  DCE: "大商",
  CZCE: "郑商",
  CFFEX: "中金",
  GFEX: "广期",
};

const IMPACT: Record<string, string> = {
  HIGH: "text-[#ff2d2d]",
  MEDIUM: "text-[#ffcc00]",
  LOW: "text-slate-500",
};

export function exLabel(code: string): string {
  return EX[code] || code || "—";
}

export function EventNoticePanel({
  data,
  error,
  loading,
}: {
  data: EventNoticeBoard | null;
  error: string | null;
  loading: boolean;
}) {
  const items = data?.items ?? [];
  if (loading && !data) {
    return <p className="px-2 py-6 text-center text-[13px] text-slate-500">拉公告…</p>;
  }
  if (error && !data) {
    return <p className="px-2 py-6 text-center text-[13px] text-destructive">{error}</p>;
  }
  if (!items.length) {
    return <p className="px-2 py-6 text-center text-[13px] text-slate-500">暂无公告</p>;
  }
  return (
    <div className="h-full overflow-y-auto">
      <ul>
        {items.map((it, i) => (
          <li
            key={it.id || `${it.title}-${i}`}
            className="flex items-start gap-1.5 border-t border-[#2a2a2a] px-2 py-1.5 first:border-t-0 hover:bg-white/[0.03]"
          >
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-baseline gap-x-1.5 text-[11px] text-slate-500">
                {it.exchange ? (
                  <span className="font-medium text-slate-300">{exLabel(it.exchange)}</span>
                ) : null}
                {it.impact ? (
                  <span className={cn("font-medium", IMPACT[it.impact] || "text-slate-500")}>{it.impact}</span>
                ) : null}
                {it.published ? <span className="font-mono tabular-nums">{it.published.slice(5, 16)}</span> : null}
              </div>
              <p className="mt-0.5 select-text text-[13px] leading-snug text-slate-100">{it.title}</p>
              {it.summary ? (
                <p className="mt-0.5 line-clamp-2 text-[12px] leading-snug text-slate-500">{it.summary}</p>
              ) : null}
            </div>
            {it.url ? (
              <a
                href={it.url}
                target="_blank"
                rel="noreferrer"
                title="打开原文"
                className="-mr-0.5 mt-0.5 shrink-0 rounded-sm p-0.5 text-slate-500 hover:bg-white/[0.06] hover:text-primary"
              >
                <ExternalLink className="h-3.5 w-3.5" />
              </a>
            ) : null}
          </li>
        ))}
      </ul>
    </div>
  );
}
