import { Landmark } from "lucide-react";
import { GlassCard } from "@/components/ui/GlassCard";
import type { StockEvents } from "@/lib/api";

function num(v: number | null | undefined, digits = 2): string {
  if (v == null || !Number.isFinite(v)) return "—";
  return v.toLocaleString("zh-CN", { maximumFractionDigits: digits });
}

function yuan(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return "—";
  const abs = Math.abs(v);
  if (abs >= 1e8) return `${(v / 1e8).toFixed(2)}亿`;
  if (abs >= 1e4) return `${(v / 1e4).toFixed(0)}万`;
  return num(v, 0);
}

function shares(v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return "—";
  const abs = Math.abs(v);
  if (abs >= 1e8) return `${(v / 1e8).toFixed(2)}亿股`;
  if (abs >= 1e4) return `${(v / 1e4).toFixed(0)}万股`;
  return `${num(v, 0)}股`;
}

const BOND_STATUS: Record<string, string> = {
  listed: "交易中",
  upcoming: "未上市",
  delisted: "已摘牌",
  unknown: "未知",
};

export function stockEventsHasRows(data: StockEvents | null): boolean {
  if (!data) return false;
  return Boolean(
    data.buyback?.length || data.pledge?.rows?.length || data.pledge?.note
    || data.survey?.length || data.bonds?.length,
  );
}

export function StockEventsCard({ data }: { data: StockEvents | null }) {
  if (!stockEventsHasRows(data) || !data) return null;
  return (
    <GlassCard className="mb-4">
      <h3 className="mb-3 flex items-center gap-1.5 text-sm font-semibold">
        <Landmark className="h-4 w-4 text-primary" /> 回购 / 质押 / 调研 / 可转债
      </h3>
      {data.buyback?.length > 0 && (
        <div className="mb-3">
          <p className="mb-1 text-xs text-muted-foreground">回购方案</p>
          {data.buyback.slice(0, 4).map((row, i) => (
            <div key={`${row.latest_notice}-${i}`} className="mb-1 text-xs">
              <span className="mr-2 font-mono text-muted-foreground">{row.latest_notice || row.plan_start || "—"}</span>
              <span>{row.progress || "进度未知"}</span>
              <span className="ml-2 text-muted-foreground">上限 {yuan(row.amount_upper)} / {shares(row.shares_upper)}</span>
              {row.done_amount != null && <span className="ml-2 text-muted-foreground">已回购 {yuan(row.done_amount)}</span>}
            </div>
          ))}
        </div>
      )}
      {(data.pledge?.rows?.length > 0 || data.pledge?.note) && (
        <div className="mb-3">
          <p className="mb-1 text-xs text-muted-foreground">股权质押 (占总股本, 股数万股)</p>
          {data.pledge.note && <p className="text-xs text-muted-foreground">{data.pledge.note}</p>}
          {data.pledge.rows.slice(0, 4).map((row) => (
            <div key={row.date} className="text-xs">
              <span className="mr-2 font-mono text-muted-foreground">{row.date}</span>
              <span>比例 {num(row.pledge_ratio_pct)}%</span>
              <span className="ml-2 text-muted-foreground">质押 {num(row.pledged_shares_10k, 0)} 万股</span>
            </div>
          ))}
        </div>
      )}
      {data.survey?.length > 0 && (
        <div className="mb-3">
          <p className="mb-1 text-xs text-muted-foreground">机构调研</p>
          {data.survey.slice(0, 4).map((row, i) => (
            <div key={`${row.notice_date}-${i}`} className="truncate text-xs">
              <span className="mr-2 font-mono text-muted-foreground">{row.survey_date || row.notice_date}</span>
              <span>{row.org_count != null ? `${num(row.org_count, 0)} 家` : "家数未披露"}</span>
              <span className="ml-2 text-muted-foreground">{row.survey_way} {row.place}</span>
            </div>
          ))}
        </div>
      )}
      {data.bonds?.length > 0 && (
        <div>
          <p className="mb-1 text-xs text-muted-foreground">可转债</p>
          {data.bonds.map((row) => (
            <div key={row.code} className="text-xs">
              <span className="mr-2">{row.name || row.code}</span>
              <span className="text-muted-foreground">{BOND_STATUS[row.status] || row.status}</span>
              <span className="ml-2 text-muted-foreground">转股价 {num(row.convert_price)} 债价 {num(row.bond_price)} 溢价 {num(row.premium_pct)}%</span>
            </div>
          ))}
        </div>
      )}
    </GlassCard>
  );
}
