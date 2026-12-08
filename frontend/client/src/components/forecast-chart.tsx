import { useEffect, useRef } from "react";
import {
  ColorType,
  createChart,
  IChartApi,
  LineSeries,
  Time,
} from "lightweight-charts";
import type { ForecastResultResponse, PriceBarResponse } from "@shared/schema";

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

  useEffect(() => {
    if (!containerRef.current) return;
    if (chartRef.current) chartRef.current.remove();

    const chart = createChart(containerRef.current, {
      width: containerRef.current.clientWidth,
      height,
      layout: {
        background: { type: ColorType.Solid, color: "transparent" },
        textColor: "hsl(210, 18%, 60%)",
        fontSize: 11,
      },
      grid: {
        vertLines: { color: "rgba(255,255,255,0.04)" },
        horzLines: { color: "rgba(255,255,255,0.04)" },
      },
      rightPriceScale: { borderColor: "rgba(255,255,255,0.07)" },
      timeScale: { borderColor: "rgba(255,255,255,0.07)", timeVisible: true },
    });

    const historySeries = chart.addSeries(LineSeries, {
      color: "hsl(210, 80%, 65%)",
      lineWidth: 2,
      title: "History",
    });
    historySeries.setData(
      bars.map((bar) => ({ time: toTime(bar.time), value: Number(bar.close) })),
    );

    if (result) {
      const forecastSeries = chart.addSeries(LineSeries, {
        color: "hsl(174, 62%, 47%)",
        lineWidth: 2,
        title: "Forecast",
      });
      const upperSeries = chart.addSeries(LineSeries, {
        color: "rgba(55, 219, 186, 0.35)",
        lineWidth: 1,
        title: "Upper 90%",
      });
      const lowerSeries = chart.addSeries(LineSeries, {
        color: "rgba(55, 219, 186, 0.35)",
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
  }, [bars, result, height]);

  return <div ref={containerRef} className="w-full" style={{ height }} data-testid="forecast-chart" />;
}
