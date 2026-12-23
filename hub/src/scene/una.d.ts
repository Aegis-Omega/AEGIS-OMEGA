export interface Una {
  piece(i: number, ok: boolean, again: boolean): void
  whole(): void
  reset(): void
  look(x: number, y: number): void
  move(on: boolean): void
  destroy(): void
}
/** Returns null when the browser has no WebGL2. */
export function createUna(canvas: HTMLCanvasElement, options: { pieces: number; still: boolean }): Una | null
