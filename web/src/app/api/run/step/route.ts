import { liveRoute } from "@/lib/live/route";
import { step, StepInput } from "@/lib/run/steps";

export const maxDuration = 60;

/** Not charged: every step opens a sealed token from a counted run, and the server counts the steps of that run. */
export const POST = liveRoute({
  input: StepInput,
  maxBytes: 2_000_000,
  charge: false,
  run: (input, { signal }) => step(input, signal),
});
