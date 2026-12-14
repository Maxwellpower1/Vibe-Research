import { useEffect, useMemo, useRef } from "react";
import { newsTag, tagColor } from "@/lib/newsTag";
import { FEED_SOURCES, feedOf, itemKey, loadTelegraph, markClsSeen, useTelegraph, type FeedSource } from "@/lib/telegraphHub";
import type { ClsTelegraphItem } from "@/lib/api";
import { cn } from "@/lib/utils";

function TagPills({
  title, extra, isNew, cats,
}: {
  title: string; extra?: string; isNew?: boolean; cats?: string[];
}) {
  const inferred = newsTag(title, extra);
  const labels = [...(cats ?? [])];
  if (inferred && !labels.includes(inferred.label)) {
    const loose = inferred.label === "宏观" || inferred.label === "政策";
    if (!loose || !labels.length) labels.push(inferred.label);
  }
  if (!labels.length && !isNew) return null;
  return (
    <span className="flex flex-wrap items-center gap-1">
      {labels.map((label) => {
        const color = tagColor(label);
        return (
          <span
            key={label}
            className="rounded-sm px-1 py-px text-[10px] leading-none"
            style={{ background: `${color}22`, color }}
          >
            {label}
          </span>
        );
      })}
      {isNew && (
        <span className="bg-primary/20 px-1 py-px text-[10px] leading-none text-primary">NEW</span>
      )}
    </span>
  );
}

function newsStamp(time: string): number {
  const ms = Date.parse((time || "").replace(" ", "T"));
  return Number.isFinite(ms) ? ms : 0;
}

/** Newest first. Same timestamp keeps the source order it was given. */
export function mergeNewsItems(
  groups: { src: FeedSource; items: ClsTelegraphItem[] }[],
): { src: FeedSource; it: ClsTelegraphItem; key: string }[] {
  const rows = groups.flatMap(({ src, items }) =>
    items.map((it, i) => ({ src, it, key: `${src}:${itemKey(it, i)}`, ms: newsStamp(it.time) })),
  );
  rows.sort((a, b) => b.ms - a.ms);
  return rows;
}

function clockOf(time: string): string {
  return (time || "").slice(11, 16) || (time || "").slice(-8, -3) || "—";
}

function NewsRow({ it, isNew, source }: { it: ClsTelegraphItem; isNew: boolean; source: FeedSource }) {
  const extra = it.content || it.summary || "";
  const body = extra && extra !== it.title ? extra : null;
  const lane = NEWS_LANES.find((l) => l.src === source);
  return (
    <article className="grid grid-cols-[2.75rem_0.75rem_minmax(0,1fr)]">
      <time className="pt-2 text-right font-mono text-[12px] tabular-nums leading-5 text-slate-400">
        {clockOf(it.time)}
      </time>
      <div className="relative">
        <span className="absolute inset-y-0 left-1/2 w-px -translate-x-1/2 bg-[#3a3a3a]" />
        <span
          className={cn(
            "absolute left-1/2 top-[0.85rem] z-[1] h-1.5 w-1.5 -translate-x-1/2 rounded-full ring-2 ring-background",
            isNew && "bg-primary",
          )}
          style={isNew ? undefined : { background: lane?.accent ?? "#64748b" }}
        />
      </div>
      <div className={cn("min-w-0 py-1.5 pr-2", isNew && "bg-primary/5")}>
        <div className="flex items-center gap-1.5">
          {lane ? (
            <span className="text-[11px] font-semibold leading-none" style={{ color: lane.accent }}>
              {lane.label}
            </span>
          ) : null}
          <TagPills title={it.title} extra={extra} isNew={isNew} cats={it.tags} />
        </div>
        <p className="mt-0.5 text-[14px] font-semibold leading-6 text-slate-100">{it.title}</p>
        {body && <p className="mt-0.5 line-clamp-2 text-[13px] leading-[1.55] text-slate-400">{body}</p>}
      </div>
    </article>
  );
}

export const NEWS_LANES: { src: FeedSource; label: string; accent: string }[] = [
  { src: "cls", label: "财联社", accent: "#ff4d4d" },
  { src: "lives", label: "新浪/见闻", accent: "#5b9cff" },
  { src: "jin10", label: "金十", accent: "#ffcc00" },
  { src: "ths", label: "同花顺", accent: "#22d3ee" },
];

export function NewsAutoBar({ auto, onAuto }: { auto: boolean; onAuto: (v: boolean) => void }) {
  return (
    <label className="flex cursor-pointer items-center gap-1 text-[12px] text-slate-400 hover:text-slate-200">
      <input
        type="checkbox"
        checked={auto}
        onChange={(e) => onAuto(e.target.checked)}
        className="accent-primary"
      />
      自动滚动
    </label>
  );
}

export function NewsFeedBar({
  source,
  auto,
  onSource,
  onAuto,
}: {
  source: FeedSource;
  auto: boolean;
  onSource: (s: FeedSource) => void;
  onAuto: (v: boolean) => void;
}) {
  const snap = useTelegraph();
  const count = feedOf(snap, source)?.count;
  return (
    <div className="flex items-center gap-1 text-[12px]">
      {NEWS_LANES.map(({ src: k, label }) => (
        <button
          key={k}
          type="button"
          onClick={() => onSource(k)}
          className={cn(
            "rounded px-1.5 py-0.5",
            source === k ? "bg-primary/15 text-primary" : "text-slate-400 hover:text-slate-200",
          )}
        >
          {label}
        </button>
      ))}
      <span className="mx-0.5 h-3 w-px bg-slate-700" />
      <label className="flex cursor-pointer items-center gap-1 text-slate-400">
        <input
          type="checkbox"
          checked={auto}
          onChange={(e) => onAuto(e.target.checked)}
          className="accent-primary"
        />
        自动滚动{count != null ? ` · ${count}条` : ""}
      </label>
    </div>
  );
}

/** One timeline. Same telegraph hub, no second poll. */
export function NewsTriple({ auto }: { auto: boolean }) {
  const boxRef = useRef<HTMLDivElement>(null);
  const snap = useTelegraph();
  const rows = useMemo(
    () => mergeNewsItems(NEWS_LANES.map(({ src }) => ({ src, items: feedOf(snap, src)?.items ?? [] }))),
    [snap],
  );
  const any = NEWS_LANES.some(({ src }) => feedOf(snap, src));
  const loading = !any && NEWS_LANES.some(({ src }) => snap.loading[src]);
  const freshSig = FEED_SOURCES.map((src) => [...(snap.fresh[src] ?? [])].join(",")).join("|");

  useEffect(() => {
    for (const src of FEED_SOURCES) void loadTelegraph(src);
  }, []);

  useEffect(() => {
    if (snap.cls) markClsSeen();
  }, [snap.cls]);

  useEffect(() => {
    if (!auto || !freshSig) return;
    boxRef.current?.scrollTo({ top: 0, behavior: "smooth" });
  }, [auto, freshSig]);

  return (
    <div ref={boxRef} className="h-full min-h-0 overflow-y-auto scroll-smooth px-1.5 py-1">
      {NEWS_LANES.map(({ src, label }) => (
        snap.err[src] ? (
          <p key={src} className="px-1 text-[12px] text-rose-400/80">{label}: {snap.err[src]}</p>
        ) : null
      ))}
      {loading && <p className="py-6 text-center text-[13px] text-slate-600">加载中…</p>}
      {any && !rows.length && <p className="py-6 text-center text-[13px] text-slate-600">暂无数据</p>}
      {rows.map((row) => (
        <NewsRow
          key={row.key}
          it={row.it}
          source={row.src}
          isNew={snap.fresh[row.src]?.has(row.key.slice(row.src.length + 1)) ?? false}
        />
      ))}
    </div>
  );
}
