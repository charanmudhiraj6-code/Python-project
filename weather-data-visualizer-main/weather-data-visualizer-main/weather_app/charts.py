from io import BytesIO

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt


def render_chart(records, metric):
    titles = {
        "temperature": ("Temperature trend", "Temperature (°C)", "#e87853"),
        "rainfall": ("Daily rainfall", "Rainfall (mm)", "#5885e6"),
    }
    if metric not in titles:
        raise ValueError("metric must be temperature or rainfall")
    title, ylabel, color = titles[metric]
    ordered = sorted(records, key=lambda row: row.date)
    figure, axis = plt.subplots(figsize=(10, 4), layout="constrained")
    figure.patch.set_facecolor("#ffffff")
    axis.set_facecolor("#ffffff")
    if ordered:
        values = [getattr(row, "temperature_c" if metric == "temperature" else "rainfall_mm")
                  for row in ordered]
        dates = [row.date for row in ordered]
        if metric == "temperature":
            axis.plot(dates, values, color=color, linewidth=2.4, marker="o", markersize=4)
            axis.fill_between(dates, values, min(0, min(values)), color=color, alpha=0.11)
        else:
            axis.bar(dates, values, color=color, width=0.7, alpha=0.82)
        axis.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
        figure.autofmt_xdate()
    else:
        axis.text(0.5, 0.5, "No records for this date range", ha="center", va="center",
                  transform=axis.transAxes, color="#667085")
    axis.set_title(title, loc="left", fontsize=14, fontweight="bold", color="#18243a", pad=18)
    axis.set_ylabel(ylabel, color="#667085")
    axis.grid(axis="y", color="#e9edf3", linewidth=0.8)
    axis.set_axisbelow(True)
    axis.spines[["top", "right", "left"]].set_visible(False)
    axis.spines["bottom"].set_color("#e9edf3")
    axis.tick_params(colors="#667085", length=0, pad=8)
    output = BytesIO()
    figure.savefig(output, format="png", dpi=150, facecolor=figure.get_facecolor())
    plt.close(figure)
    output.seek(0)
    return output
