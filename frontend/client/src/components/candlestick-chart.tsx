import { useEffect, useRef, useCallback } from "react";
import {
  createChart,
  IChartApi,
  ColorType,
  CrosshairMode,
  CandlestickSeries,
  HistogramSeries,
  Time,
} from "lightweight-charts";
import type { PriceBarResponse } from "@shared/schema";
import { useTheme } from "../lib/theme-context";

interface Props {
  bars: PriceBarResponse[];
  ticker: string;
  interval: string;
  height?: number;
}

// Convert ISO datetime string to Unix timestamp (seconds) for lightweight-charts
function toTime(dateStr: string): Time {
  return (new Date(dateStr).getTime() / 1000) as Time;
}

export default function CandlestickChart({ bars, ticker, interval, height = 420 }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const { theme } = useTheme();

  const createAndFill = useCallback(() => {
    if (!containerRef.current) return;

    if (chartRef.current) {
      chartRef.current.remove();
      chartRef.current = null;
    }

    // Colors follow the active theme via CSS variables
    const css = getComputedStyle(document.documentElement);
    const v = (name: string) => `hsl(${css.getPropertyValue(name).trim()})`;
    const va = (name: string, alpha: number) => `hsl(${css.getPropertyValue(name).trim()} / ${alpha})`;
    const muted = v("--muted-foreground");
    const border = v("--border");
    const primary = v("--primary");
    const up = v("--candle-up");
    const down = v("--candle-down");

    const chart = createChart(containerRef.current, {
      width: containerRef.current.clientWidth,
      height,
      layout: {
        background: { type: ColorType.Solid, color: "transparent" },
        textColor: muted,
        fontSize: 11,
        fontFamily: "'JetBrains Mono', 'ui-monospace', monospace",
      },
      grid: {
        vertLines: { color: va("--border", 0.5) },
        horzLines: { color: va("--border", 0.5) },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: {
          color: va("--primary", 0.4),
          width: 1,
          style: 1,
          labelBackgroundColor: primary,
        },
        horzLine: {
          color: va("--primary", 0.4),
          width: 1,
          style: 1,
          labelBackgroundColor: primary,
        },
      },
      rightPriceScale: {
        borderColor: border,
        scaleMargins: { top: 0.1, bottom: 0.28 },
      },
      timeScale: {
        borderColor: border,
        timeVisible: true,
        secondsVisible: false,
      },
      handleScroll: { mouseWheel: true, pressedMouseMove: true },
      handleScale: { axisPressedMouseMove: true, mouseWheel: true, pinch: true },
    });

    // v5 API: addSeries(CandlestickSeries, options)
    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: up,
      downColor: down,
      borderUpColor: up,
      borderDownColor: down,
      wickUpColor: up,
      wickDownColor: down,
    });

    // v5 API: addSeries(HistogramSeries, options)
    const volumeSeries = chart.addSeries(HistogramSeries, {
      priceFormat: { type: "volume" },
      priceScaleId: "volume",
    });

    chart.priceScale("volume").applyOptions({
      scaleMargins: { top: 0.78, bottom: 0 },
    });

    if (bars.length > 0) {
      const candles = bars
        .filter((b) => b.open != null && b.high != null && b.low != null)
        .map((b) => ({
          time: toTime(b.time),
          open: Number(b.open),
          high: Number(b.high),
          low: Number(b.low),
          close: Number(b.close),
        }))
        .sort((a, b) => (a.time as number) - (b.time as number));

      const volumes = bars
        .filter((b) => b.volume != null)
        .map((b) => ({
          time: toTime(b.time),
          value: b.volume!,
          color:
            Number(b.close) >= Number(b.open)
              ? va("--candle-up", 0.3)
              : va("--candle-down", 0.3),
        }))
        .sort((a, b) => (a.time as number) - (b.time as number));

      candleSeries.setData(candles);
      if (volumes.length > 0) volumeSeries.setData(volumes);
      chart.timeScale().fitContent();
    }

    chartRef.current = chart;

    const ro = new ResizeObserver((entries) => {
      const w = entries[0]?.contentRect.width;
      if (w && chartRef.current) chartRef.current.applyOptions({ width: w });
    });
    ro.observe(containerRef.current);

    return () => {
      ro.disconnect();
      if (chartRef.current) {
        chartRef.current.remove();
        chartRef.current = null;
      }
    };
  }, [bars, height, theme]);

  useEffect(() => {
    const cleanup = createAndFill();
    return cleanup;
  }, [createAndFill]);

  return (
    <div
      ref={containerRef}
      style={{ height }}
      className="w-full rounded-md overflow-hidden"
      data-testid="candlestick-chart"
    />
  );
}
