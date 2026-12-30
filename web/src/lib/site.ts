export const AUTHOR = "Built by Jayanth Balaji Uppu";
export const CODE = "https://github.com/jayAInth/belegt";
export const OTHERS = {
  "ai-act-reader": "https://ai-act-reader-8ij0ig.amplify.app",
  "attribution-lab": "https://attribution-lab.amplify.app",
  brandcheck: "https://brandcheck.amplify.app",
  "german-chat-judge": "https://german-chat-judge.amplify.app",
  "llm-cost-gateway": "https://llm-cost-gateway.amplify.app",
};

/** Runs before the first paint, so that a chosen theme does not flash. */
export const THEME_KEY = "belegt.theme";
export const THEME_SCRIPT = `try{const t=localStorage.getItem("${THEME_KEY}");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t}catch{}`;
