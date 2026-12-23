import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card } from "./Card";

export interface RunsBarDatum {
  label: string;
  runs: number;
}

export interface RunsBarChartProps {
  data: RunsBarDatum[];
  caption?: string;
  emptyMessage?: string;
  height?: number;
}

interface CustomTooltipProps {
  active?: boolean;
  payload?: Array<{ value: number }>;
  label?: string;
}

function ChartTooltip({ active, payload, label }: CustomTooltipProps) {
  if (!active || !payload || payload.length === 0) return null;
  return (
    <div className="tf-overlay-shadow rounded-md border border-border bg-surface px-2.5 py-1.5 text-xs">
      <p className="font-medium text-text">{label}</p>
      <p className="mt-0.5 font-mono text-[11px] tabular-nums text-text-secondary">
        {payload[0].value} run(s)
      </p>
    </div>
  );
}

export function RunsBarChart({
  data,
  caption = "Runs per day",
  emptyMessage = "No test runs recorded yet. Live chart bars populate once test runs are executed.",
  height = 196,
}: RunsBarChartProps) {
  const hasData = data.length > 0 && data.some((d) => d.runs > 0);

  return (
    <Card className="relative px-4 pt-4 pb-3">
      <div style={{ height }} className="w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={hasData ? data : []} margin={{ top: 8, right: 8, left: -18, bottom: 2 }}>
            <CartesianGrid stroke="#1f1f22" vertical={false} />
            <XAxis
              dataKey="label"
              axisLine={false}
              tickLine={false}
              tick={{ fill: "#71717a", fontSize: 11 }}
            />
            <YAxis
              allowDecimals={false}
              axisLine={false}
              tickLine={false}
              domain={hasData ? [0, "auto"] : [0, 16]}
              ticks={hasData ? undefined : [0, 4, 8, 12, 16]}
              tick={{ fill: "#71717a", fontSize: 11 }}
            />
            <Tooltip content={<ChartTooltip />} cursor={{ fill: "rgba(40, 40, 42, 0.35)" }} />
            <Bar
              dataKey="runs"
              fill="#2063ef"
              activeBar={{ fill: "#3b82f6" }}
              radius={[4, 4, 0, 0]}
              maxBarSize={38}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {!hasData && (
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center px-6 pb-6">
          <p className="rounded-md border border-border bg-bg/90 px-3 py-1.5 text-center text-xs text-text-muted">
            {emptyMessage}
          </p>
        </div>
      )}

      <p className="mt-1 text-center text-[11px] font-medium text-text-secondary">{caption}</p>
    </Card>
  );
}
