"""OHLC bar chart with price channels, SMA42, RSI above and MACD below, optionally SCTR on top."""

import io

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter

from equity_scan.indicators import macd, price_channels, rsi, sma


def chart_png(bars: pd.DataFrame, title: str, years: int, log_scale: bool = False,
              sctr: pd.Series | None = None) -> bytes:
    # Indicators use the full history so they are warmed up when the window starts
    channels = price_channels(bars["High"], bars["Low"])
    average = sma(bars["Close"], 42)
    strength = rsi(bars["Close"])
    momentum = macd(bars["Close"])

    shown = bars.index > bars.index[-1] - pd.DateOffset(years=years)
    bars, channels, average = bars[shown], channels[shown], average[shown]
    strength, momentum = strength[shown], momentum[shown]
    x = mdates.date2num(bars.index)
    step = (x[-1] - x[0]) / max(len(x) - 1, 1) or 1

    panels = 4 if sctr is not None else 3
    ratios = [1, 3.5, 1.5] if sctr is None else [1, 1, 3.5, 1.5]
    fig, axes = plt.subplots(
        panels, 1, sharex=True, figsize=(10, 7 if sctr is None else 8.5),
        height_ratios=ratios, layout="constrained")
    *rank_axis, top, price, bottom = axes
    axes[0].set_title(title, loc="left", fontsize=11)

    if sctr is not None:
        rank_axis[0].plot(x, sctr.reindex(bars.index), color="#00796b", linewidth=1)
        for level in (40, 70):
            rank_axis[0].axhline(level, color="grey", linewidth=0.6, linestyle="--")
        rank_axis[0].set_ylim(0, 100)
        rank_axis[0].set_yticks([40, 70])
        rank_axis[0].set_ylabel("SCTR", fontsize=8)

    top.plot(x, strength, color="#6a3d9a", linewidth=1)
    for level in (30, 70):
        top.axhline(level, color="grey", linewidth=0.6, linestyle="--")
    top.set_ylim(0, 100)
    top.set_yticks([30, 70])
    top.set_ylabel("RSI(14)", fontsize=8)

    colors = ["#1a7f37" if c >= o else "#c62828" for o, c in zip(bars["Open"], bars["Close"])]
    price.vlines(x, bars["Low"], bars["High"], colors=colors, linewidth=1)
    price.hlines(bars["Open"], x - 0.4 * step, x, colors=colors, linewidth=1)
    price.hlines(bars["Close"], x, x + 0.4 * step, colors=colors, linewidth=1)
    price.plot(x, channels["upper"], color="#1f77b4", linewidth=0.8, label="Price channel (21)")
    price.plot(x, channels["lower"], color="#1f77b4", linewidth=0.8)
    price.plot(x, channels["center"], color="#1f77b4", linewidth=0.7, linestyle=":")
    price.plot(x, average, color="#e67e00", linewidth=1.2, label="SMA(42)")
    price.legend(loc="upper left", fontsize=8, frameon=False)
    if log_scale:
        price.set_yscale("log")
        price.yaxis.set_major_locator(LogLocator(subs=(1, 2, 5)))
        price.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
        price.yaxis.set_minor_formatter(NullFormatter())

    bottom.bar(x, momentum["hist"], width=0.7 * step, color="#9e9e9e", label="Histogram")
    bottom.plot(x, momentum["macd"], color="black", linewidth=1, label="MACD(12,26)")
    bottom.plot(x, momentum["signal"], color="#c62828", linewidth=0.9, label="Signal(9)")
    bottom.axhline(0, color="grey", linewidth=0.6)
    bottom.legend(loc="upper left", fontsize=8, frameon=False, ncols=3)
    if years > 6:
        bottom.xaxis.set_major_locator(mdates.YearLocator(2))
    bottom.xaxis.set_major_formatter(mdates.DateFormatter("%Y" if years > 6 else "%b %Y"))

    for axis in axes:
        axis.grid(alpha=0.25)
        axis.tick_params(labelsize=8)
        axis.yaxis.tick_right()

    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=90)
    plt.close(fig)
    return buffer.getvalue()
