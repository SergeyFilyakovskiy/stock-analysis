import { useEffect, useRef } from "react";
import {
  ColorType,
  createChart,
  IChartApi,
  LineSeries,
  Time,
} from "lightweight-charts";
import type { ForecastResultResponse, PriceBarResponse } from "@shared/schema";
import { useTheme } from "../lib/theme-context";

interface Props {
  bars: PriceBarResponse[];
  result: ForecastResultResponse | null;
  height?: number;
}

function toTime(value: string): Time {
  return (new Date(value).getTime() / 1000) as Time;
}

export default function ForecastChart({ bars, result, height = 420 }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const { theme } = useTheme();

  useEffect(() => {
    if (!containerRef.current) return;
    if (chartRef.current) chartRef.current.remove();

    // Colors follow the active theme via CSS variables
    const css = getComputedStyle(document.documentElement);
    const v = (name: string) => `hsl(${css.getPropertyValue(name).trim()})`;
    const va = (name: string, alpha: number) => `hsl(${css.getPropertyValue(name).trim()} / ${alpha})`;
    const border = v("--border");
    const primary = v("--primary");

    const chart = createChart(containerRef.current, {
      width: containerRef.current.clientWidth,
      height,
      layout: {
        background: { type: ColorType.Solid, color: "transparent" },
        textColor: v("--muted-foreground"),
        fontSize: 11,
      },
      grid: {
        vertLines: { color: va("--border", 0.5) },
        horzLines: { color: va("--border", 0.5) },
      },
      rightPriceScale: { borderColor: border },
      timeScale: { borderColor: border, timeVisible: true },
    });

    const historySeries = chart.addSeries(LineSeries, {
      color: theme === "dark" ? "hsl(210, 80%, 65%)" : "hsl(210, 80%, 45%)",
      lineWidth: 2,
      title: "History",
    });
    historySeries.setData(
      bars.map((bar) => ({ time: toTime(bar.time), value: Number(bar.close) })),
    );

    if (result) {
      const forecastSeries = chart.addSeries(LineSeries, {
        color: primary,
        lineWidth: 2,
        title: "Forecast",
      });
      const upperSeries = chart.addSeries(LineSeries, {
        color: va("--primary", 0.35),
        lineWidth: 1,
        title: "Upper 90%",
      });
      const lowerSeries = chart.addSeries(LineSeries, {
        color: va("--primary", 0.35),
        lineWidth: 1,
        title: "Lower 90%",
      });
      forecastSeries.setData([
        { time: toTime(bars[bars.length - 1]?.time ?? result.base_date), value: result.base_price },
        ...result.points.map((point) => ({ time: toTime(point.target_date), value: point.price })),
      ]);
      upperSeries.setData(result.points.map((point) => ({
        time: toTime(point.target_date),
        value: point.upper,
      })));
      lowerSeries.setData(result.points.map((point) => ({
        time: toTime(point.target_date),
        value: point.lower,
      })));
    }

    chart.timeScale().fitContent();
    chartRef.current = chart;
    const observer = new ResizeObserver((entries) => {
      const width = entries[0]?.contentRect.width;
      if (width) chart.applyOptions({ width });
    });
    observer.observe(containerRef.current);
    return () => {
      observer.disconnect();
      chart.remove();
      chartRef.current = null;
    };
  }, [bars, result, height, theme]);

  return <div ref={containerRef} className="w-full" style={{ height }} data-testid="forecast-chart" />;
}
