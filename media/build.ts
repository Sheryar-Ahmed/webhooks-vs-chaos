import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { renderFlow } from "./flow.ts";
import { renderGrid, type Run } from "./grid.ts";

/** Rebuilds the pictures in the README: npm run build */
const RESULTS = new URL("../results/full-2026-12-28/", import.meta.url);
const here = (name: string): URL => new URL(name, import.meta.url);

const files = readdirSync(RESULTS).filter((name) => name.endsWith(".json"));
const runs = files.flatMap((name) => JSON.parse(readFileSync(new URL(name, RESULTS), "utf8")) as Run[]);

writeFileSync(here("results.svg"), renderGrid(runs, "Average of 5 runs. Same payments and same faults for everyone."));
console.log(await renderFlow(fileURLToPath(here("flow.gif"))));
