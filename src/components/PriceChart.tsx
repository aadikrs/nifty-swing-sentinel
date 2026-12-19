import { useEffect, useRef } from "react";
import { ColorType, LineStyle, createChart, type IChartApi } from "lightweight-charts";
import type { Result } from "../types";

interface Props { r: Result; entry: number | null; stop: number | null; target: number | null }

export default function PriceChart({ r, entry, stop, target }: Props) {
  const el = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);

  useEffect(() => {
    if (!el.current || !r.bars?.length) return;
    const chart = createChart(el.current, {
      height: 360,
      layout: { background: { type: ColorType.Solid, color: "#FBFCFD" }, textColor: "#14213D" },
      grid: { vertLines: { color: "#E4E8ED" }, horzLines: { color: "#E4E8ED" } },
      rightPriceScale: { borderColor: "#CBD2DB" },
      timeScale: { borderColor: "#CBD2DB" },
    });
    chartRef.current = chart;

    const candles = chart.addCandlestickSeries({ upColor: "#0F766E", downColor: "#B42318", borderVisible: false, wickUpColor: "#0F766E", wickDownColor: "#B42318" });
    candles.setData(r.bars.map((b) => ({ time: b.t, open: b.o, high: b.h, low: b.l, close: b.c })));

    const line = (vals: (number | null)[] | undefined, color: string, title: string) => {
      const s = chart.addLineSeries({ color, lineWidth: 2, priceLineVisible: false, lastValueVisible: false, title });
      s.setData((vals ?? []).flatMap((v, i) => (v == null || !r.bars ? [] : [{ time: r.bars[i].t, value: v }])));
    };
    line(r.ema20, "#E09F1F", "20 EMA");
    line(r.ema50, "#5B6678", "50 EMA");

    const vol = chart.addHistogramSeries({ priceFormat: { type: "volume" }, priceScaleId: "" });
    vol.priceScale().applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
    vol.setData(r.bars.map((b) => ({ time: b.t, value: b.v, color: b.c >= b.o ? "#0F766E55" : "#B4231855" })));

    const hl = (price: number | null, color: string, title: string) =>
      price != null && candles.createPriceLine({ price, color, lineWidth: 2, lineStyle: LineStyle.Dashed, axisLabelVisible: true, title });
    hl(entry, "#14213D", "Entry");
    hl(stop, "#B42318", "Stop");
    hl(target, "#0F766E", "Target");

    chart.timeScale().fitContent();
    const ro = new ResizeObserver(() => el.current && chart.applyOptions({ width: el.current.clientWidth }));
    ro.observe(el.current);
    return () => { ro.disconnect(); chart.remove(); chartRef.current = null; };
  }, [r, entry, stop, target]);

  if (!r.bars?.length) return <p className="py-10 text-center text-sm text-mute">No chart data for this ticker (data incomplete).</p>;
  return <div ref={el} className="w-full" role="img" aria-label={`Daily candlestick chart for ${r.symbol}`} />;
}
