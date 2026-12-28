import { COLOR, svg, text } from "./style.ts";

/** One run, as `python -m experiment --output` writes it. */
export interface Run {
  approach: string;
  fault: string;
  valid: boolean;
  outcome: { lost: number; doubled: number };
}

const APPROACHES = [
  ["work-first", "Work first,", "then answer"],
  ["answer-first", "Answer first,", "work later"],
  ["check-first", "Check the ID,", "then work"],
  ["inbox", "Inbox", "in the database"],
  ["inbox-and-compare", "Inbox, and", "compare lists"],
] as const;
const FAULTS = [
  ["crashes", "5 power cuts"],
  ["duplicates", "Events sent twice"],
  ["lost-answers", "Our “got it” got lost"],
  ["slow-work", "The work got slow"],
  ["long-outage", "12 seconds offline"],
  ["our-own-mistake", "Our own wrong check"],
  ["bad-events", "Events that always fail"],
] as const;

const LEFT = 250;
const TOP = 134;
const CELL = { width: 146, height: 52, gap: 6 };
const WIDTH = LEFT + APPROACHES.length * CELL.width + 20;
const HEIGHT = TOP + FAULTS.length * CELL.height + 54;
const LOST = { fill: "#fbe3e3", ink: "#b3262a" };
const DOUBLED = { fill: "#fdeccf", ink: "#8a5200" };
const FINE = { fill: "#e3f1e4", ink: COLOR.green };

const mean = (values: readonly number[]): number => values.reduce((a, b) => a + b, 0) / values.length;
/** Never rounds a problem down to zero. */
const show = (value: number): string => (value > 0 && value < 1 ? "under 1" : String(Math.round(value)));

export function renderGrid(runs: readonly Run[], note: string): string {
  const out = [text(20, 42, "How many of about 2,000 payments went wrong", { size: 23, weight: 700 })];
  APPROACHES.forEach(([, first, second], column) => {
    const x = LEFT + column * CELL.width + CELL.width / 2 - CELL.gap / 2;
    const strong = column >= 3;
    out.push(
      text(x, 88, first, { size: 16, weight: 700, anchor: "middle", fill: strong ? COLOR.green : COLOR.ink }),
      text(x, 109, second, { size: column === 3 ? 14 : 16, weight: column === 3 ? 400 : 700, anchor: "middle", fill: strong ? COLOR.green : COLOR.ink }),
    );
  });
  FAULTS.forEach(([fault, name], row) => {
    const y = TOP + row * CELL.height;
    out.push(text(20, y + 29, name, { size: 17 }));
    APPROACHES.forEach(([approach], column) => {
      const mine = runs.filter((run) => run.approach === approach && run.fault === fault);
      if (mine.length === 0 || mine.some((run) => !run.valid)) throw new Error(`no good runs for ${approach}, ${fault}`);
      const lost = mean(mine.map((run) => run.outcome.lost));
      const doubled = mean(mine.map((run) => run.outcome.doubled));
      const words = [lost > 0 ? `${show(lost)} lost` : "", doubled > 0 ? `${show(doubled)} doubled` : ""].filter(Boolean);
      const look = lost > 0 ? LOST : doubled > 0 ? DOUBLED : FINE;
      const x = LEFT + column * CELL.width;
      const width = CELL.width - CELL.gap;
      out.push(
        `<rect x="${x}" y="${y}" width="${width}" height="${CELL.height - CELL.gap}" rx="8" fill="${look.fill}"/>`,
        text(x + width / 2, y + 29, words.join(", ") || "0", { size: words.length > 1 ? 13 : words.join().length > 12 ? 15 : 17, weight: 700, fill: look.ink, anchor: "middle" }),
      );
    });
  });
  out.push(text(20, HEIGHT - 20, note, { size: 14, fill: COLOR.muted }));
  return svg(WIDTH, HEIGHT, "Payments lost or doubled by five ways to receive webhooks, under seven faults", out);
}
