"""Vẽ pareto.csv (bài 3) thành biểu đồ SVG, chỉ dùng thư viện chuẩn (không cần matplotlib).

    python ex03_cascade_pareto/cascade.py          # sinh pareto.csv
    python ex03_cascade_pareto/plot_pareto.py      # sinh pareto.svg

Trục x: cost per resolved ticket (USD), trục y: resolution rate.
Đường nét đứt ngang là eval gate 90%; điểm tô đậm là ngưỡng được chọn.
"""

from __future__ import annotations

import csv
import sys

W, H = 720, 460
LEFT, RIGHT, TOP, BOTTOM = 80, 30, 50, 60
GATE = 0.90


def main(src: str = "pareto.csv", dst: str = "pareto.svg") -> None:
    with open(src, encoding="utf-8") as f:
        rows = [
            {k: float(v) for k, v in r.items()}
            for r in csv.DictReader(f)
        ]
    # Gộp các ngưỡng cho cùng một điểm (ví dụ 0.0–0.3 đều không escalate ticket nào).
    points: dict[tuple[float, float], list[float]] = {}
    for r in rows:
        key = (round(r["cost_per_resolved"], 6), round(r["resolution_rate"], 4))
        points.setdefault(key, []).append(r["threshold"])

    xs = [k[0] for k in points]
    ys = [k[1] for k in points]
    x_max = max(xs) * 1.08
    y_min, y_max = min(min(ys), GATE) - 0.02, 1.0

    def sx(x: float) -> float:
        return LEFT + x / x_max * (W - LEFT - RIGHT)

    def sy(y: float) -> float:
        return TOP + (y_max - y) / (y_max - y_min) * (H - TOP - BOTTOM)

    passing = [(k, v) for k, v in points.items() if k[1] >= GATE]
    chosen = min(passing, key=lambda kv: kv[0][0])[0] if passing else None

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="sans-serif" font-size="12">',
        f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
        f'<text x="{W / 2}" y="24" text-anchor="middle" font-size="15" font-weight="600">'
        "Cascade Haiku 5.5 → Sonnet 5.5: cost per resolved vs resolution rate</text>",
    ]
    # Lưới và nhãn trục.
    for i in range(6):
        x = x_max * i / 5
        out.append(f'<line x1="{sx(x):.1f}" y1="{TOP}" x2="{sx(x):.1f}" y2="{H - BOTTOM}" stroke="#eee"/>')
        out.append(f'<text x="{sx(x):.1f}" y="{H - BOTTOM + 18}" text-anchor="middle" fill="#555">${x:.4f}</text>')
    steps = 5
    for i in range(steps + 1):
        y = y_min + (y_max - y_min) * i / steps
        out.append(f'<line x1="{LEFT}" y1="{sy(y):.1f}" x2="{W - RIGHT}" y2="{sy(y):.1f}" stroke="#eee"/>')
        out.append(f'<text x="{LEFT - 8}" y="{sy(y) + 4:.1f}" text-anchor="end" fill="#555">{y:.0%}</text>')
    out.append(f'<line x1="{LEFT}" y1="{H - BOTTOM}" x2="{W - RIGHT}" y2="{H - BOTTOM}" stroke="#333"/>')
    out.append(f'<line x1="{LEFT}" y1="{TOP}" x2="{LEFT}" y2="{H - BOTTOM}" stroke="#333"/>')
    out.append(f'<text x="{(LEFT + W - RIGHT) / 2}" y="{H - 18}" text-anchor="middle">Cost per resolved ticket (USD)</text>')
    out.append(f'<text transform="translate(20 {(TOP + H - BOTTOM) / 2}) rotate(-90)" text-anchor="middle">Resolution rate</text>')

    # Eval gate.
    out.append(f'<line x1="{LEFT}" y1="{sy(GATE):.1f}" x2="{W - RIGHT}" y2="{sy(GATE):.1f}" '
               'stroke="#c0392b" stroke-dasharray="6 4"/>')
    out.append(f'<text x="{W - RIGHT - 4}" y="{sy(GATE) - 6:.1f}" text-anchor="end" fill="#c0392b">eval gate 90%</text>')

    # Đường nối các điểm theo cost tăng dần.
    ordered = sorted(points.items())
    path = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for (x, y), _ in ordered)
    out.append(f'<polyline points="{path}" fill="none" stroke="#2c6fbb" stroke-width="2"/>')
    for (x, y), ths in ordered:
        is_chosen = (x, y) == chosen
        label = f"th {ths[0]:.1f}" if len(ths) == 1 else f"th {ths[0]:.1f}–{ths[-1]:.1f}"
        out.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="{7 if is_chosen else 4}" '
                   f'fill="{"#e67e22" if is_chosen else "#2c6fbb"}"/>')
        out.append(f'<text x="{sx(x) + 9:.1f}" y="{sy(y) + 14:.1f}" fill="#333">{label}</text>')
    if chosen:
        out.append(f'<text x="{sx(chosen[0]) + 9:.1f}" y="{sy(chosen[1]) - 10:.1f}" fill="#e67e22" '
                   f'font-weight="600">ngưỡng chọn</text>')
    out.append("</svg>")

    with open(dst, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print(f"Đã ghi {dst} ({len(points)} điểm)")


if __name__ == "__main__":
    main(*sys.argv[1:])
