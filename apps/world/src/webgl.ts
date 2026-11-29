/**
 * Can this device draw the world? three.js (r163+) needs WebGL 2, so a WebGL 1 device gets the 2D list,
 * never a broken canvas. The probe frees its context at once. From the owner's AI_World (webgl.ts).
 */
export function hasWebGL2(make: () => HTMLCanvasElement = () => document.createElement("canvas")): boolean {
  try {
    const gl = make().getContext("webgl2");
    if (!gl) return false;
    gl.getExtension("WEBGL_lose_context")?.loseContext();
    return true;
  } catch {
    return false;
  }
}
