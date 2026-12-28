import sharp from "sharp";
import { COLOR, svg, text } from "./style.ts";

/**
 * The same payments and the same power cuts for two receivers: one says "got
 * it" and keeps the work in memory, the other saves the event first. The rules
 * are real, but the pace is chosen to show the problem in a few seconds. The
 * measured numbers are in results/.
 */
const WIDTH = 1000;
const HEIGHT = 580;
const FRAME_MS = 50;
/** Everything repeats after this time, so the animation has no visible start. */
const LOOP = 12_000;
const PAYMENTS = 34;
const CUTS = [3050, 8256];
const DOWN = 1500;

/** Times in ms. */
const FLY = 850;
const BACK = 600;
const ANSWER = 550;
const TO_INBOX = 250;
const WORK = 1500;
const COIN = 600;
const FALL = 900;

const GOLD = "#f2b200";
const SENDER = { x: 20, y: 20, width: 150, height: 476 };
const LANE = { x: 188, width: 792, height: 230, step: 246 };
const SERVER = { x: 330, y: 50, width: 132, height: 164 };
const STORE = { x: 506, y: 50, width: 262, height: 164 };
const BANK = { x: 822, y: 50, width: 142, height: 164 };
const SLOT = { width: 42, height: 34, gap: 6, columns: 5 };
const SLOTS = 15;

type Way = "memory" | "inbox";
interface Point { x: number; y: number }
interface Job {
  /** Trips that ended at a dead server. */
  bounced: number[];
  sent: number;
  arrive: number;
  stored: number;
  workFrom: number;
  done: number;
  lost: number;
  slot: number;
}

const cutTimes = [-2, -1, 0, 1].flatMap((n) => CUTS.map((cut) => n * LOOP + cut));
const cutAt = (t: number): number | undefined => cutTimes.find((cut) => t >= cut && t < cut + DOWN);
const nextCut = (t: number): number => cutTimes.find((cut) => cut > t) ?? Infinity;

/** Same payments at the same times for both. Small steps off the beat look natural. */
const starts = [-2, -1, 0].flatMap((n) =>
  Array.from({ length: PAYMENTS }, (_, i) => n * LOOP + ((i + 0.3 * Math.sin(i * 2.4)) * LOOP) / PAYMENTS),
);

export function run(way: Way): Job[] {
  const jobs = starts.map((start): Job => {
    const bounced: number[] = [];
    let sent = start;
    for (let cut = cutAt(sent + FLY); cut !== undefined; cut = cutAt(sent + FLY)) {
      bounced.push(sent);
      // The sender waits and tries again. The first ones come back first.
      sent = Math.max(cut + DOWN - FLY + 250 + 0.35 * (sent + FLY - cut), sent + FLY + BACK + 100);
    }
    const arrive = sent + FLY;
    const stored = arrive + (way === "inbox" ? TO_INBOX : 0);
    // A dead server cannot say "got it", so no cut may fall in this moment.
    if (way === "inbox" && nextCut(arrive) <= stored) throw new Error(`the power cut at ${nextCut(arrive)} hits a save`);
    let workFrom = stored + 100;
    let lost = Infinity;
    if (way === "memory") {
      if (nextCut(arrive) < workFrom + WORK) lost = nextCut(arrive);
    } else {
      // The event is safe, so the work just starts again after the restart.
      const down = cutAt(workFrom);
      if (down !== undefined) workFrom = down + DOWN + 200;
      else if (nextCut(workFrom) < workFrom + WORK) workFrom = nextCut(workFrom) + DOWN + 200;
    }
    return { bounced, sent, arrive, stored, workFrom, done: lost < Infinity ? Infinity : workFrom + WORK, lost, slot: -1 };
  });
  const byTime = [...jobs].sort((a, b) => a.stored - b.stored);
  for (const job of byTime) {
    const taken = new Set(byTime.filter((o) => o.slot >= 0 && Math.min(o.done, o.lost) > job.stored).map((o) => o.slot));
    job.slot = Array.from({ length: SLOTS }, (_, i) => i).find((slot) => !taken.has(slot)) ?? -1;
    if (job.slot < 0) throw new Error("too few slots for this many events");
  }
  return jobs;
}

const clamp = (n: number): number => Math.max(0, Math.min(1, n));
const mix = (a: Point, b: Point, t: number): Point => ({ x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t });
const smooth = (t: number): number => t * t * (3 - 2 * t);

const envelope = (p: Point, look: { color?: string; turn?: number; opacity?: number; scale?: number } = {}): string => {
  const { color = COLOR.blue, turn = 0, opacity = 1, scale = 1 } = look;
  return (
    `<g transform="translate(${p.x.toFixed(1)} ${p.y.toFixed(1)}) rotate(${turn.toFixed(0)}) scale(${scale.toFixed(2)})" opacity="${opacity.toFixed(2)}">` +
    `<rect x="-17" y="-12" width="34" height="24" rx="4" fill="${color}" stroke="${COLOR.card}" stroke-width="2"/>` +
    `<path d="M-14 -9L0 3L14 -9" fill="none" stroke="${COLOR.card}" stroke-width="2" stroke-linejoin="round"/>` +
    `<circle cy="4" r="6" fill="${GOLD}" stroke="${COLOR.card}" stroke-width="1.5"/></g>`
  );
};
const coin = (p: Point): string =>
  `<g transform="translate(${p.x.toFixed(1)} ${p.y.toFixed(1)})"><circle r="11" fill="${GOLD}" stroke="${COLOR.card}" stroke-width="2"/><circle r="6.5" fill="none" stroke="${COLOR.card}" stroke-width="1.5"/></g>`;
const gotIt = (p: Point): string =>
  `<g transform="translate(${p.x.toFixed(1)} ${p.y.toFixed(1)})"><circle r="9" fill="${COLOR.green}" stroke="${COLOR.card}" stroke-width="2"/><path d="M-4 0L-1 3.5L4.5 -3.5" fill="none" stroke="${COLOR.card}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></g>`;
const bolt = (x: number, y: number, scale: number): string =>
  `<path transform="translate(${x} ${y}) scale(${scale})" d="M4 -20L-11 4H-1L-5 20L11 -5H1z" fill="${GOLD}"/>`;
const wire = (a: Point, b: Point): string =>
  `<line x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}" stroke="#c6d0dc" stroke-width="2"/>`;
const box = (b: { x: number; y: number; width: number; height: number }, top: number, look: string): string =>
  `<rect x="${b.x}" y="${top + b.y}" width="${b.width}" height="${b.height}" rx="10" ${look}/>`;

const slotAt = (top: number, slot: number): Point => ({
  x: STORE.x + 14 + (slot % SLOT.columns) * (SLOT.width + SLOT.gap) + SLOT.width / 2,
  y: top + STORE.y + 42 + Math.floor(slot / SLOT.columns) * (SLOT.height + SLOT.gap) + SLOT.height / 2,
});

function drawLane(way: Way, jobs: readonly Job[], t: number, top: number): string[] {
  const middle = top + SERVER.y + SERVER.height / 2;
  const from: Point = { x: SENDER.x + SENDER.width, y: middle - 14 };
  const door: Point = { x: SERVER.x, y: middle - 14 };
  const answerFrom: Point = { x: SERVER.x, y: middle + 22 };
  const answerTo: Point = { x: SENDER.x + SENDER.width, y: middle + 22 };
  const bank: Point = { x: BANK.x, y: middle };
  const storeOut: Point = { x: STORE.x + STORE.width, y: middle };
  const cut = cutAt(t);
  const safe = way === "inbox";
  const out: string[] = [
    `<rect x="${LANE.x}" y="${top}" width="${LANE.width}" height="${LANE.height}" rx="14" fill="${COLOR.panel}"/>`,
    text(LANE.x + 18, top + 33, safe ? "Save it first, then say “got it”" : "Say “got it” first, work later", { size: 19, weight: 700 }),
    wire(from, door), wire(answerFrom, answerTo), wire({ x: SERVER.x + SERVER.width, y: middle }, { x: STORE.x, y: middle }), wire(storeOut, bank),
  ];

  const dead = cut !== undefined;
  const serverLook = dead ? `fill="#2b2b2b" stroke="${COLOR.red}" stroke-width="4"` : `fill="${COLOR.card}" stroke="${COLOR.ink}" stroke-width="2"`;
  // Memory is a part of the server. The database is not.
  out.push(box(safe ? SERVER : { ...SERVER, width: STORE.x + STORE.width + 10 - SERVER.x }, top, serverLook));
  const label = SERVER.x + SERVER.width / 2;
  out.push(text(label, top + SERVER.y + 28, "Server", { size: 17, weight: 700, anchor: "middle", fill: dead ? COLOR.card : COLOR.ink }));
  if (dead) out.push(bolt(label, middle, 1.5), text(label, top + SERVER.y + 146, "power cut", { size: 15, weight: 700, anchor: "middle", fill: COLOR.card }));
  else out.push(...[0, 1, 2].map((i) =>
    `<rect x="${label - 34}" y="${middle - 26 + i * 22}" width="68" height="16" rx="4" fill="${COLOR.empty}"/><circle cx="${label - 24}" cy="${middle - 18 + i * 22}" r="3.5" fill="${COLOR.green}"/>`));

  if (safe) out.push(box(STORE, top, `fill="${COLOR.card}" stroke="${COLOR.green}" stroke-width="2.5"`));
  const storeInk = dead && !safe ? COLOR.card : COLOR.ink;
  out.push(text(STORE.x + 14, top + STORE.y + 27, safe ? "Inbox" : "Memory", { size: 17, weight: 700, fill: storeInk }));
  if (safe) out.push(text(STORE.x + STORE.width - 14, top + STORE.y + 27, dead ? "still here" : "in the database", { size: 14, weight: dead ? 700 : 400, fill: dead ? COLOR.green : COLOR.muted, anchor: "end" }));
  for (let slot = 0; slot < SLOTS; slot++) {
    const p = slotAt(top, slot);
    out.push(`<rect x="${p.x - SLOT.width / 2}" y="${p.y - SLOT.height / 2}" width="${SLOT.width}" height="${SLOT.height}" rx="6" fill="none" stroke="${dead && !safe ? "#5a5a5a" : COLOR.line}" stroke-width="1.3" stroke-dasharray="4 3"/>`);
  }

  const inLoop = (at: number): boolean => at >= 0 && at <= t;
  const credited = jobs.filter((job) => inLoop(job.done + COIN)).length;
  const lost = jobs.filter((job) => inLoop(job.lost)).length;
  out.push(
    box(BANK, top, `fill="${COLOR.card}" stroke="${COLOR.line}" stroke-width="1.5"`),
    text(BANK.x + BANK.width / 2, top + BANK.y + 28, "Customers", { size: 17, weight: 700, anchor: "middle" }),
    text(BANK.x + BANK.width / 2, top + BANK.y + 62, `${credited} credited`, { size: 16, anchor: "middle", fill: COLOR.muted }),
    text(BANK.x + BANK.width / 2, top + BANK.y + 112, String(lost), { size: 44, weight: 700, anchor: "middle", fill: lost > 0 ? COLOR.red : COLOR.green }),
    text(BANK.x + BANK.width / 2, top + BANK.y + 140, "lost", { size: 17, weight: 700, anchor: "middle", fill: lost > 0 ? COLOR.red : COLOR.green }),
  );

  const falling: string[] = [];
  for (const job of jobs) {
    for (const sent of job.bounced) {
      const back = sent + FLY;
      if (t >= sent && t < back) out.push(envelope(mix(from, door, (t - sent) / FLY)));
      else if (t >= back && t < back + BACK) out.push(envelope(mix(door, from, (t - back) / BACK), { color: COLOR.muted }));
    }
    if (t >= job.sent && t < job.arrive) out.push(envelope(mix(from, door, (t - job.sent) / FLY)));
    if (t >= job.stored && t < job.stored + ANSWER) out.push(gotIt(mix(answerFrom, answerTo, (t - job.stored) / ANSWER)));
    if (t >= job.arrive && t < job.stored) out.push(envelope(mix(door, slotAt(top, job.slot), smooth((t - job.arrive) / TO_INBOX))));
    const place = slotAt(top, job.slot);
    if (t >= job.stored && t < Math.min(job.done, job.lost)) {
      const working = !dead && t >= job.workFrom;
      // Work that a power cut stops starts again later, so its first try is drawn too.
      const first = job.stored + 100;
      const share = working ? (t - job.workFrom) / WORK : !dead && t < job.workFrom && job.workFrom > first && nextCut(first) + DOWN + 200 === job.workFrom && t < nextCut(first) ? (t - first) / WORK : 0;
      out.push(envelope({ x: place.x, y: place.y - 2 }, { scale: 0.7 + 0.3 * clamp((t - job.stored + 80) / 160) }));
      if (share > 0) out.push(`<rect x="${place.x - 17}" y="${place.y + 11}" width="34" height="5" rx="2.5" fill="${COLOR.empty}"/><rect x="${place.x - 17}" y="${place.y + 11}" width="${(34 * clamp(share)).toFixed(1)}" height="5" rx="2.5" fill="${COLOR.green}"/>`);
    }
    if (t >= job.done && t < job.done + COIN) out.push(coin(mix(place, { x: BANK.x + 6, y: middle }, smooth((t - job.done) / COIN))));
    if (t >= job.lost && t < job.lost + FALL) {
      const s = (t - job.lost) / FALL;
      const side = (job.slot % 2 === 0 ? -1 : 1) * 26 * s;
      falling.push(envelope({ x: place.x + side, y: place.y - 30 * s + 130 * s * s }, { color: COLOR.red, turn: side * 5, opacity: 1 - s ** 3 }));
    }
  }
  out.push(...falling);
  return out;
}

const LANES = [run("memory"), run("inbox")] as const;

export function drawFrame(t: number): string {
  return svg(WIDTH, HEIGHT, "Two servers lose power while handling the same payments. One forgets them, the other does not.", [
    ...drawLane("memory", LANES[0], t, 20),
    ...drawLane("inbox", LANES[1], t, 20 + LANE.step),
    box(SENDER, 0, `fill="${COLOR.ink}"`),
    text(SENDER.x + SENDER.width / 2, 226, "Payment", { size: 21, weight: 700, fill: COLOR.card, anchor: "middle" }),
    text(SENDER.x + SENDER.width / 2, 252, "company", { size: 21, weight: 700, fill: COLOR.card, anchor: "middle" }),
    envelope({ x: SENDER.x + SENDER.width / 2, y: 292 }, { scale: 1.6 }),
    text(20, 548, "Same payments, same power cuts. Only one server remembers.", { size: 25, weight: 700 }),
  ]);
}

export async function renderFlow(file: string): Promise<string> {
  const count = LOOP / FRAME_MS;
  const images = await Promise.all(
    Array.from({ length: count }, (_, i) =>
      sharp(Buffer.from(drawFrame(i * FRAME_MS))).flatten({ background: COLOR.card }).png().toBuffer(),
    ),
  );
  await sharp(images, { join: { animated: true } })
    // One delay per frame: a single number is applied to the first frame only.
    .gif({ delay: images.map(() => FRAME_MS), loop: 0, colours: 96, dither: 0, effort: 7 })
    .toFile(file);
  return `${count} frames, ${LOOP / 1000} s`;
}
