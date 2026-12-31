/** The public demo: a build without a server, that answers from a recording of the API. */
export const DEMO = import.meta.env.MODE === "demo";
/** The same day as TODAY in tools/demo_data.py. */
export const DEMO_TODAY = "2026-10-15";
export const READ_ONLY = "Na demonstração, nada é salvo.";
export const REPOSITORY = "https://github.com/jorgevvs2/pigbot";

let recorded: Record<string, unknown> | undefined;

export async function demoFetch(method: string, path: string): Promise<Response> {
  if (method !== "GET") return Response.json({ detail: READ_ONLY }, { status: 403 });
  if (!recorded) {
    const response = await fetch("./demo.json");
    if (!response.ok) throw new Error("The recording is missing.");
    recorded = (await response.json()) as Record<string, unknown>;
  }
  return Object.hasOwn(recorded, path)
    ? Response.json(recorded[path])
    : Response.json({ detail: "Isto não faz parte da demonstração." }, { status: 404 });
}
