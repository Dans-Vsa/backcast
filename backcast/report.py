"""Write the backtest and the forecast as one HTML page that needs no other files."""

import json
import math
from html import escape
from string import Template

from . import __version__
from .backtest import fold_errors
from .models import MODELS
from .series import labels


def render(series, season, horizon, folds, scores, forecast):
    """Return the page. `scores` are the ranked models, `forecast` is the one that was chosen."""
    chosen = forecast.score
    name = escape(series.name)
    digits = decimals([score.mae for score in scores])
    rank = scores.index(chosen) + 1
    standing = "ranked first" if rank == 1 else f"ranked {rank} of {len(scores)}"
    return PAGE.substitute(
        style=STYLE,
        script=SCRIPT,
        name=name,
        facts=f"{len(series.values):,} points, {series.frequency}, {' to '.join(_ends(series.dates))}",
        lead=f"{chosen.model} {standing}. Its predictions missed by {chosen.mae:,.{digits}f} on average "
             f"over {_count(folds, 'test round')} of {_count(horizon, 'step')}.",
        about=f"{chosen.model}: {escape(MODELS[chosen.model].__doc__)}",
        chart=_chart(series, horizon, folds, forecast),
        cycle="season" if season > 1 else "value",
        ranking=_ranking(scores, chosen, digits),
        folds=_folds(series, horizon, folds, scores, chosen, digits),
        upcoming=_upcoming(forecast),
        settings=f"Season {season}, horizon {horizon}, folds {folds}, interval {forecast.level}%. "
                 f"Made with backcast {__version__}.",
    )


def decimals(numbers):
    """Decimal places that show the largest number with four significant digits."""
    largest = max(map(abs, numbers))
    return max(0, 3 - math.floor(math.log10(largest))) if largest else 0


def ticks(low, high):
    """Round axis values, about five of them, that enclose low and high."""
    if low == high:
        low, high = low - (abs(low) or 1) / 10, high + (abs(high) or 1) / 10
    rough = (high - low) / 4
    power = 10.0 ** math.floor(math.log10(rough))
    step = next(power * size for size in (1, 2, 2.5, 5, 10) if power * size >= rough * 0.999)
    places = max(0, 1 - math.floor(math.log10(step)))  # one spare digit, for steps such as 2.5
    return [round(n * step, places) for n in range(math.floor(low / step), math.ceil(high / step) + 1)]


def _count(number, noun):
    return f"{number} {noun}{'' if number == 1 else 's'}"


def _ends(dates):
    shown = labels(dates)
    return shown[0], shown[-1]


def _chart(series, horizon, folds, forecast):
    """Recent history, what the model would have said in every test round, and what it says now."""
    total = len(series.values)
    recent = min(total, max(60, (folds + 3) * horizon, 2 * series.season))
    actual = series.values[total - recent:]
    dates = labels(series.dates[total - recent:] + forecast.dates)

    tested = recent - folds * horizon
    errors = forecast.score.errors
    past = [value + error for value, error in zip(actual[tested:], errors, strict=True)]
    lows = [value - forecast.margin for value in forecast.values]
    highs = [value + forecast.margin for value in forecast.values]

    everything = actual + past + lows + highs
    axis = ticks(min(everything), max(everything))
    bottom, top = axis[0], axis[-1]
    count = len(dates)

    def x(position):
        return round((position + 0.5) / count * 100, 3)

    def y(value):
        return round((top - value) / (top - bottom) * 100, 3)

    def line(start, values):
        if len(values) == 1:  # a line needs two points, so draw a short dash
            return f"M{x(start - 0.3)} {y(values[0])}H{x(start + 0.3)}"
        return "M" + "L".join(f"{x(start + n)} {y(value)}" for n, value in enumerate(values))

    rounds = "".join(line(tested + n, past[n:n + horizon]) for n in range(0, len(past), horizon))
    band = (f"M{x(recent - 0.5)} {y(highs[0])}L" + "L".join(f"{x(recent + n)} {y(v)}" for n, v in enumerate(highs))
            + f"L{x(count - 0.5)} {y(highs[-1])}L{x(count - 0.5)} {y(lows[-1])}L"
            + "L".join(f"{x(recent + n)} {y(v)}" for n, v in reversed(list(enumerate(lows))))
            + f"L{x(recent - 0.5)} {y(lows[0])}Z")

    axis_digits = max(len(f"{value:.10g}".partition(".")[2]) for value in axis)
    grid = "".join(f'<path class="grid" d="M0 {y(value)}H100"/>' for value in axis)
    y_labels = "".join(f'<span style="top:{y(value)}%">{value:,.{axis_digits}f}</span>' for value in axis)
    marks = sorted({round(n * (count - 1) / 4) for n in range(5)})
    x_labels = "".join(f'<span style="left:{x(at)}%">{dates[at]}</span>' for at in marks)

    digits = decimals(everything)
    points = []
    for at, date in enumerate(dates):
        ahead = at - recent
        rows = []
        if ahead < 0:
            rows.append(["actual", f"{actual[at]:,.{digits}f}"])
            if at >= tested:
                rows.append(["predicted", f"{past[at - tested]:,.{digits}f}"])
        else:
            rows.append(["predicted", f"{forecast.values[ahead]:,.{digits}f}"])
            rows.append([f"{forecast.level}% interval", f"{lows[ahead]:,.{digits}f} to {highs[ahead]:,.{digits}f}"])
        points.append([date, rows])

    scope = "All" if recent == total else f"The last {recent} of {total:,}"
    return CHART.substitute(
        scope=f"{scope} points, then the next {_count(horizon, 'step')}.",
        model=forecast.score.model, level=forecast.level, grid=grid, band=band, actual=line(0, actual),
        predicted=rounds + line(recent, forecast.values), start=x(recent - 0.5),
        y_labels=y_labels, x_labels=x_labels,
        points=json.dumps(points),
    )


def _ranking(scores, chosen, digits):
    worst = max(score.mae for score in scores) or 1
    rows = []
    for score in scores:
        mase = "n/a" if score.mase is None else f"{score.mase:,.2f}"
        rows.append(
            f'<tr{_mark(score, chosen)}><th scope="row">{score.model}</th>'
            f'<td class="bar"><i style="width:{score.mae / worst * 100:.1f}%"></i></td>'
            f"<td>{score.mae:,.{digits}f}</td><td>{score.rmse:,.{digits}f}</td><td>{mase}</td></tr>"
        )
    return "\n".join(rows)


def _folds(series, horizon, folds, scores, chosen, digits):
    first = len(series.values) - folds * horizon
    starts = labels(series.dates)[first::horizon]
    table = {score.model: fold_errors(score, horizon) for score in scores}
    best = [min(column) for column in zip(*table.values())]
    wins = sum(mine == lowest for mine, lowest in zip(table[chosen.model], best))

    head = "".join(f'<th scope="col">{start}</th>' for start in starts)
    rows = []
    for score in scores:
        cells = "".join(
            f'<td class="best">{error:,.{digits}f}<span class="hidden"> (lowest)</span></td>' if error == lowest
            else f"<td>{error:,.{digits}f}</td>"
            for error, lowest in zip(table[score.model], best)
        )
        rows.append(f'<tr{_mark(score, chosen)}><th scope="row">{score.model}</th>{cells}</tr>')
    return FOLDS.substitute(
        summary=f"{chosen.model} had the lowest error in {wins} of {_count(folds, 'round')}.",
        head=head, rows="\n".join(rows),
    )


def _upcoming(forecast):
    digits = decimals([abs(value) + forecast.margin for value in forecast.values])
    return "\n".join(
        f'<tr><th scope="row">{date}</th>'
        + "".join(f"<td>{number:,.{digits}f}</td>"
                  for number in (value, value - forecast.margin, value + forecast.margin))
        + "</tr>"
        for date, value in zip(labels(forecast.dates), forecast.values, strict=True)
    )


def _mark(score, chosen):
    return ' class="chosen"' if score is chosen else ""


PAGE = Template("""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>$name forecast</title>
<style>$style</style>
</head>
<body>
<main>
<header>
<h1>$name</h1>
<p class="lead">$lead</p>
<p class="note">$facts</p>
</header>
$chart
<section>
<h2>Which model did best</h2>
<p class="note">Lowest average miss (MAE) first. RMSE counts large misses for more. MASE compares
MAE with repeating the previous $cycle: below 1 is better.</p>
<div class="scroll" tabindex="0" role="region" aria-label="Model ranking">
<table class="ranking">
<thead><tr><th scope="col">Model</th><td class="bar"></td><th scope="col">MAE</th>
<th scope="col">RMSE</th><th scope="col">MASE</th></tr></thead>
<tbody>
$ranking
</tbody>
</table>
</div>
<p class="note">$about</p>
</section>
$folds
<section>
<h2>Forecast values</h2>
<div class="scroll" tabindex="0" role="region" aria-label="Forecast values">
<table>
<thead><tr><th scope="col">Date</th><th scope="col">Forecast</th><th scope="col">Low</th>
<th scope="col">High</th></tr></thead>
<tbody>
$upcoming
</tbody>
</table>
</div>
</section>
<footer>$settings</footer>
</main>
<script>$script</script>
</body>
</html>
""")

CHART = Template("""<section>
<h2>Forecast</h2>
<p class="note">$scope Blue lines over the history are what $model predicted in each test round,
before seeing those points.</p>
<ul class="legend">
<li><i class="actual"></i>Actual</li>
<li><i class="predicted"></i>Predicted by $model</li>
<li><i class="band"></i>$level% interval</li>
</ul>
<div class="chart">
<div class="y" aria-hidden="true">$y_labels</div>
<div class="plot" id="plot" tabindex="0" role="group"
 aria-label="Chart of actual and predicted values. Use the left and right arrow keys to read each point.">
<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
$grid
<path class="band" d="$band"/>
<path class="start" d="M$start 0V100"/>
<path class="actual" d="$actual"/>
<path class="predicted" d="$predicted"/>
</svg>
<div id="cursor" hidden></div>
<div id="tip" role="status" hidden></div>
</div>
<div class="x" aria-hidden="true">$x_labels</div>
</div>
<script type="application/json" id="points">$points</script>
</section>""")

FOLDS = Template("""<section>
<h2>Error in each test round</h2>
<p class="note">$summary Each column is one round, named by its first date. The lowest MAE is in bold and underlined.</p>
<div class="scroll" tabindex="0" role="region" aria-label="Error in each test round">
<table>
<thead><tr><th scope="col">Model</th>$head</tr></thead>
<tbody>
$rows
</tbody>
</table>
</div>
</section>""")

STYLE = """
:root { color-scheme: light; --blue: #0f62fe; --ink: #161616; --muted: #525252; --gray: #8c8c8c; --line: #e0e0e0; }
* { box-sizing: border-box; }
body { margin: 0; background: #fff; color: var(--ink); letter-spacing: .16px;
  font: 400 16px/1.5 "IBM Plex Sans", system-ui, Arial, sans-serif; }
main { max-width: 1056px; margin: 0 auto; padding: 48px 16px 32px; }
h1 { margin: 0 0 16px; font-size: 42px; font-weight: 300; line-height: 1.2; letter-spacing: 0; overflow-wrap: anywhere; }
h2 { margin: 0 0 8px; font-size: 24px; font-weight: 400; line-height: 1.33; letter-spacing: 0; }
p { max-width: 70ch; margin: 0 0 16px; }
.lead { font-size: 20px; line-height: 1.4; letter-spacing: 0; }
.note, footer { color: var(--muted); font-size: 14px; line-height: 1.43; }
section { margin-top: 48px; }
footer { margin-top: 48px; padding-top: 16px; border-top: 1px solid var(--line); }
.legend { display: flex; flex-wrap: wrap; gap: 4px 24px; margin: 0 0 16px; padding: 0; list-style: none; font-size: 14px; }
.legend li { display: flex; align-items: center; gap: 8px; }
.legend i { width: 16px; height: 2px; }
i.actual { background: var(--gray); }
i.predicted { background: var(--blue); }
.legend i.band { height: 12px; background: #0f62fe26; }
.chart { display: grid; grid-template-columns: auto 1fr; gap: 8px; color: var(--muted); font-size: 12px;
  line-height: 16px; font-variant-numeric: tabular-nums; }
.y { display: grid; justify-items: end; position: relative; }
.y span { grid-area: 1 / 1; position: relative; height: 0; line-height: 0; }
.plot { position: relative; height: 320px; touch-action: pan-y; }
.plot svg { display: block; width: 100%; height: 100%; overflow: visible; }
.plot path { fill: none; stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; vector-effect: non-scaling-stroke; }
.plot .grid, .plot .start { stroke: var(--line); stroke-width: 1; }
.plot .start { stroke: var(--gray); }
.plot .actual { stroke: var(--gray); }
.plot .predicted { stroke: var(--blue); }
.plot .band { fill: #0f62fe26; stroke: none; }
.x { grid-column: 2; position: relative; height: 16px; }
.x span { position: absolute; transform: translateX(-50%); white-space: nowrap; }
.x span:first-child { transform: none; }
.x span:last-child { transform: translateX(-100%); }
#cursor { position: absolute; top: 0; bottom: 0; width: 1px; background: var(--ink); pointer-events: none; }
#tip { position: absolute; top: 0; padding: 8px 12px; background: var(--ink); color: #c6c6c6; white-space: nowrap;
  pointer-events: none; }
#tip b { color: #fff; font-weight: 600; }
#tip div { margin-top: 4px; }
.scroll { position: relative; overflow-x: auto; margin-bottom: 16px; }
:focus-visible { outline: 2px solid var(--blue); outline-offset: 2px; }
table { width: 100%; border-collapse: collapse; font-size: 14px; line-height: 18px; font-variant-numeric: tabular-nums; }
th, td { padding: 8px 16px; border-bottom: 1px solid var(--line); text-align: right; font-weight: 400; white-space: nowrap; }
th:first-child { padding-left: 8px; text-align: left; }
thead > tr > * { background: #f4f4f4; font-weight: 600; }
.chosen > * { font-weight: 600; }
.bar { width: 40%; min-width: 96px; padding-right: 0; }
.bar i { display: block; height: 12px; border-radius: 0 4px 4px 0; background: #c6c6c6; }
.chosen .bar i { background: var(--blue); }
.best { font-weight: 600; text-decoration: underline; text-underline-offset: 4px; }
.hidden { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
@media (max-width: 671px) {
  h1 { font-size: 32px; }
  .plot { height: 240px; }
  .x span:not(:first-child, :last-child) { display: none; }
  .bar { display: none; }
  th, td { padding: 8px; }
}
@media print { .bar i, .legend i, thead th { print-color-adjust: exact; } }
"""

SCRIPT = """
const points = JSON.parse(document.getElementById("points").textContent);
const [plot, cursor, tip] = ["plot", "cursor", "tip"].map((id) => document.getElementById(id));
let at = points.length - 1;

function show(index) {
  at = Math.max(0, Math.min(points.length - 1, index));
  const [date, rows] = points[at];
  tip.replaceChildren(date, ...rows.map(([label, value]) => {
    const row = document.createElement("div");
    const strong = document.createElement("b");
    strong.textContent = value;
    row.append(strong, " " + label);
    return row;
  }));
  cursor.hidden = tip.hidden = false;
  const left = (at + 0.5) / points.length * plot.clientWidth;
  cursor.style.left = left + "px";
  const side = left > plot.clientWidth / 2 ? left - tip.offsetWidth - 8 : left + 8;
  tip.style.left = Math.max(0, Math.min(side, plot.clientWidth - tip.offsetWidth)) + "px";
}
function hide() { cursor.hidden = tip.hidden = true; }

function point(event) {
  const box = plot.getBoundingClientRect();
  show(Math.floor((event.clientX - box.left) / box.width * points.length));
}
plot.addEventListener("pointermove", point);
plot.addEventListener("pointerdown", point);
plot.addEventListener("pointerleave", hide);
plot.addEventListener("focus", () => show(at));
plot.addEventListener("blur", hide);
plot.addEventListener("keydown", (event) => {
  const target = { ArrowLeft: at - 1, ArrowRight: at + 1, Home: 0, End: points.length - 1 }[event.key];
  if (target === undefined) return;
  event.preventDefault();
  show(target);
});
"""
