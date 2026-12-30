import { liveRoute } from "@/lib/live/route";
import { start, StartInput } from "@/lib/run/steps";

/** Counts one run and hands out its token. No page is opened and no model is called here. */
export const POST = liveRoute({ input: StartInput, maxBytes: 4_000, run: async (input) => start(input) });
