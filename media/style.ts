/** Shared look of every picture in the README. */
export const COLOR = {
  ink: "#191919",
  muted: "#666666",
  line: "#c2c2c2",
  empty: "#e7e7e7",
  panel: "#f6f7f9",
  card: "#ffffff",
  blue: "#257de0",
  red: "#dc3c3d",
  green: "#006c10",
  violet: "#6a4ce2",
} as const;

export const FONT = `font-family="'Segoe UI', system-ui, -apple-system, Helvetica, Arial, sans-serif"`;

export interface TextStyle {
  size: number;
  fill?: string;
  weight?: number;
  anchor?: "start" | "middle" | "end";
}

export function text(x: number, y: number, body: string, style: TextStyle): string {
  const { size, fill = COLOR.ink, weight = 400, anchor = "start" } = style;
  return `<text x="${x}" y="${y}" font-size="${size}" fill="${fill}" font-weight="${weight}" text-anchor="${anchor}">${body}</text>`;
}

export function svg(width: number, height: number, label: string, body: readonly string[]): string {
  return [
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" ${FONT} role="img" aria-label="${label}">`,
    `<rect width="${width}" height="${height}" rx="12" fill="${COLOR.card}"/>`,
    ...body,
    "</svg>\n",
  ].join("\n");
}
