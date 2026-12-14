import { useLayoutEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { CalendarDays, Flame, Landmark, RefreshCw, Rss, Twitter } from "lucide-react";
import { AskAiButton } from "@/components/ui/AskAiButton";
import { CockpitLayout, type CockpitRow } from "@/components/cockpit/CockpitLayout";
import { NewsAutoBar, NewsTriple } from "@/components/cockpit/NewsCockpitPanel";
import { FreshTag } from "@/components/deriv/derivShared";
import { EventCalPanel } from "@/components/event/EventCalPanel";
import { WatchCalList } from "@/components/event/WatchCalList";
import { EventNoticePanel } from "@/components/event/EventNoticePanel";
import { mergeHotTabs, RankBoard, RankList, sopilotItems, useRankTab } from "@/components/event/EventRankPanel";
import { usePolling } from "@/hooks/usePolling";
import { api, type EventCalBoard, type EventNoticeBoard, type EventRankBoard, type EventRankItem } from "@/lib/api";
import { FEED_SOURCES, peekTelegraphItems } from "@/lib/telegraphHub";
import { cn } from "@/lib/utils";

const HOT_PREFER = ["财联社", "东方财富", "华尔街见闻", "金十", "微博"];

function packCal(cal: EventCalBoard | null): string[] {
  const days = cal?.days ?? [];
  if (!days.length) return ["未取到"];
  const out: string[] = [];
  for (const g of days.slice(0, 5)) {
    out.push(`${g.date}`);
    for (const t of g.items.slice(0, 8)) out.push(`- ${t}`);
  }
  return out;
}

function packItems(title: string, items: EventRankItem[]): string[] {
  const lines = ["", `## ${title}`];
  if (!items.length) {
    lines.push("未取到");
    return lines;
  }
  for (const it of items.slice(0, 12)) {
    const who = it.handle ? `@${it.handle} ` : "";
    lines.push(`${it.rank}. ${who}${it.title}`);
  }
  return lines;
}

function packNotices(board: EventNoticeBoard | null): string[] {
  const items = board?.items ?? [];
  if (!items.length) return ["未取到"];
  return items.slice(0, 12).map((it) => {
    const who = [it.published, it.exchange, it.impact].filter(Boolean).join(" ");
    return `- ${who} ${it.title}`.trim();
  });
}

function packEventContext(
  cal: EventCalBoard | null,
  notices: EventNoticeBoard | null,
  ranks: EventRankBoard | null,
  hotItems: EventRankItem[],
): string {
  const lines = ["# 资讯页快照"];
  const names = { cls: "财联社", lives: "新浪/见闻", jin10: "金十", ths: "同花顺" } as const;
  for (const src of FEED_SOURCES) {
    const news = peekTelegraphItems(src).slice(0, 10);
    lines.push("", `## 快讯 (${names[src]})`);
    if (!news.length) lines.push("未取到");
    else {
      for (const it of news) {
        lines.push(`- ${it.time || ""} ${it.title}`);
      }
    }
  }
  lines.push("", "## 财经日历");
  lines.push(...packCal(cal));
  lines.push("", notices?.src === "ths" ? "## 公告" : "## 交易所公告");
  lines.push(...packNotices(notices));
  lines.push(...packItems("X起爆", sopilotItems(ranks?.sopilot)));
  lines.push(...packItems("热榜", hotItems));
  return lines.join("\n");
}

export function EventCockpit() {
  const [headerSlot, setHeaderSlot] = useState<HTMLElement | null>(null);
  const [newsAuto, setNewsAuto] = useState(true);
  const [tick, setTick] = useState(0);
  const [calMode, setCalMode] = useState<"market" | "watch">("market");
  const [noticeMode, setNoticeMode] = useState<"exch" | "ths">("exch");

  useLayoutEffect(() => {
    setHeaderSlot(document.getElementById("cockpit-header-actions"));
  }, []);

  const calPoll = usePolling(() => api.eventCalendar(), 300_000, [tick], true);
  const noticePoll = usePolling(() => api.eventNotices(), 300_000, [tick], true);
  const thsNoticePoll = usePolling(
    () => api.eventNotices("ths"),
    300_000,
    [tick],
    noticeMode === "ths",
  );
  const rankPoll = usePolling(() => api.eventRanks("sopilot,newsnow,rebang"), 180_000, [tick], true);
  const ranks = rankPoll.data;
  const hotTabs = useMemo(
    () => mergeHotTabs(ranks?.newsnow?.tabs, ranks?.rebang?.tabs),
    [ranks?.newsnow?.tabs, ranks?.rebang?.tabs],
  );
  const hot = useRankTab(hotTabs, HOT_PREFER);
  const soItems = sopilotItems(ranks?.sopilot);

  const boards = useMemo(() => {
    const topLeft: CockpitRow[] = [
    {
      defaultH: 1,
      panels: [
        {
          id: "event-cal",
          title: "财经日历",
          hint: "全市场日程, 或按自选看财报 / 解禁 / 除权",
          icon: <CalendarDays size={14} />,
          accent: "#ffcc00",
          defaultW: 0.46,
          mobileH: "h-[48vh]",
          right: <FreshTag updated={calPoll.updated} />,
          bodyClassName: "overflow-hidden",
          body: (
            <div className="flex h-full min-h-0 flex-col">
              <div className="flex shrink-0 gap-1 px-2 pt-1">
                <button type="button" onClick={() => setCalMode("market")} className={cn("rounded px-2 py-0.5 text-[11px]", calMode === "market" ? "bg-primary/20 text-primary" : "text-slate-400")}>全市场</button>
                <button type="button" onClick={() => setCalMode("watch")} className={cn("rounded px-2 py-0.5 text-[11px]", calMode === "watch" ? "bg-primary/20 text-primary" : "text-slate-400")}>自选</button>
              </div>
              <div className="min-h-0 flex-1">
                {calMode === "watch" ? <WatchCalList /> : (
                  <EventCalPanel
                    data={calPoll.data}
                    error={calPoll.error}
                    loading={!calPoll.data && !calPoll.error}
                  />
                )}
              </div>
            </div>
          ),
        },
        {
          id: "event-notice",
          title: "交易所公告",
          hint: "期货所时间线, 或同花顺公司公告",
          icon: <Landmark size={14} />,
          accent: "#fb7185",
          defaultW: 0.54,
          mobileH: "h-[48vh]",
          right: <FreshTag updated={noticeMode === "ths" ? thsNoticePoll.updated : noticePoll.updated} />,
          bodyClassName: "overflow-hidden",
          body: (
            <div className="flex h-full min-h-0 flex-col">
              <div className="flex shrink-0 gap-1 px-2 pt-1">
                <button type="button" onClick={() => setNoticeMode("exch")} className={cn("rounded px-2 py-0.5 text-[11px]", noticeMode === "exch" ? "bg-primary/20 text-primary" : "text-slate-400")}>期货所</button>
                <button type="button" onClick={() => setNoticeMode("ths")} className={cn("rounded px-2 py-0.5 text-[11px]", noticeMode === "ths" ? "bg-primary/20 text-primary" : "text-slate-400")}>公告</button>
              </div>
              <div className="min-h-0 flex-1">
                {noticeMode === "ths" ? (
                  <EventNoticePanel
                    data={thsNoticePoll.data}
                    error={thsNoticePoll.error}
                    loading={!thsNoticePoll.data && !thsNoticePoll.error}
                  />
                ) : (
                  <EventNoticePanel
                    data={noticePoll.data}
                    error={noticePoll.error}
                    loading={!noticePoll.data && !noticePoll.error}
                  />
                )}
              </div>
            </div>
          ),
        },
      ],
    },
    ];
    const bottomLeft: CockpitRow[] = [
    {
      defaultH: 1,
      panels: [
        {
          id: "event-sopilot",
          title: "X起爆",
          hint: "推文起爆",
          icon: <Twitter size={14} />,
          accent: "#1d9bf0",
          defaultW: 0.42,
          mobileH: "h-[52vh]",
          bodyClassName: "overflow-hidden",
          body: (
            <RankList
              items={soItems}
              tweet
              loading={!ranks && !rankPoll.error}
              error={rankPoll.error}
            />
          ),
        },
        {
          id: "event-hot",
          title: "热榜",
          hint: "聚合",
          icon: <Flame size={14} />,
          accent: "#2ee59d",
          defaultW: 0.58,
          mobileH: "h-[52vh]",
          bodyClassName: "overflow-hidden",
          body: (
            <RankBoard
              tabs={hotTabs.map((t) => ({ id: t.id, name: t.name, count: t.items.length }))}
              value={hot.id}
              onChange={hot.setId}
              items={hot.items}
              loading={!ranks && !rankPoll.error}
              error={rankPoll.error}
            />
          ),
        },
      ],
    },
    ];
    const newsCol: CockpitRow[] = [
      {
        defaultH: 1,
        panels: [
          {
            id: "event-news",
            title: "实时新闻",
            hint: "四源按时间合成",
            icon: <Rss size={14} />,
            accent: "#ffcc00",
            defaultW: 1,
            mobileH: "h-[70vh]",
            right: <NewsAutoBar auto={newsAuto} onAuto={setNewsAuto} />,
            bodyClassName: "overflow-hidden",
            body: <NewsTriple auto={newsAuto} />,
          },
        ],
      },
    ];
    return { topLeft, bottomLeft, newsCol };
  }, [
    newsAuto, calMode, noticeMode, calPoll.data, calPoll.error, calPoll.updated,
    noticePoll.data, noticePoll.error, noticePoll.updated,
    thsNoticePoll.data, thsNoticePoll.error, thsNoticePoll.updated,
    ranks, rankPoll.error, soItems, hotTabs, hot.id, hot.items,
  ]);

  const headerActions = (
    <>
      <button
        type="button"
        onClick={() => setTick((n) => n + 1)}
        className={cn(
          "inline-flex h-6 items-center gap-1 rounded border border-slate-700/60 px-2 text-[12px] text-slate-400 transition-colors hover:border-primary/50 hover:text-primary",
        )}
        title="重拉日历、公告和热榜"
      >
        <RefreshCw className="h-3 w-3" />
        刷新
      </button>
      <AskAiButton
        context=""
        getContext={() => packEventContext(
          calPoll.data,
          noticeMode === "ths" ? thsNoticePoll.data : noticePoll.data,
          ranks,
          hot.items,
        )}
        label="问 AI"
        scopeKey="event"
        suggestions={[
          "近几日财经日历里哪些值得盯?",
          "交易所公告里哪些保证金或涨跌停有变?",
          "结合快讯和热榜, 日历里哪些和新闻对得上?",
          "X起爆和国内热榜里哪些跟盘面有关?",
        ]}
      />
    </>
  );

  return (
    <div className="relative flex flex-col bg-background lg:h-full lg:min-h-0 lg:flex-1 lg:overflow-hidden">
      {headerSlot ? createPortal(headerActions, headerSlot) : null}
      <div className="flex min-h-0 flex-1 flex-col gap-px bg-[#2a2a2a] lg:h-full lg:flex-row">
        <div className="flex min-h-0 min-w-0 flex-col lg:h-full lg:w-[48%]">
          <div className="flex min-h-0 flex-col lg:h-1/2">
            <CockpitLayout rows={boards.topLeft} />
          </div>
          <div className="flex min-h-0 flex-1 flex-col lg:h-1/2">
            <CockpitLayout rows={boards.bottomLeft} />
          </div>
        </div>
        <div className="flex min-h-0 min-w-0 flex-col lg:h-full lg:w-[52%]">
          <CockpitLayout rows={boards.newsCol} />
        </div>
      </div>
    </div>
  );
}
