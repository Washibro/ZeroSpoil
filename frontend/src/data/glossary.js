export const GLOSSARY_TERMS = {
  fefo: {
    category: "Shelf-Life Rotation",
    title: "FEFO Batches (First Expired, First Out)",
    easyWords: "Ship and display the crate expiring soonest before touching fresher stock in the back.",
    dhakaWorkflow: "Tracks all 108 active batches across 12 Dhaka branches (Shwapno, Agora, Meena Bazar, Unimart, Daily Shopping) against USDA FoodKeeper thresholds.",
  },
  markdown: {
    category: "Revenue Recovery",
    title: "Dynamic Markdown (20–40% Cap)",
    easyWords: "A controlled 20% to 40% discount 48 hours before expiry so shoppers buy stock instead of writing it off.",
    dhakaWorkflow: "Enforces a margin-floor guardrail and waits for M-09 human sign-off before changing store prices.",
  },
  benchmark: {
    category: "Verified Performance",
    title: "30% Waste & 87.78% Diversion Benchmark",
    easyWords: "Compares fixed daily pushes (Policy A) against Retail AI (Policy B) and Circular Recovery (Policy C).",
    dhakaWorkflow: "Across 12 branches (30 days), cuts edible waste 38.89% (5,940 → 3,630 kg) and diverts 2,904 kg to biogas/compost.",
  },
  rebalance: {
    category: "Smart Logistics",
    title: "Net-Profit Inter-Store Rebalancing",
    easyWords: "Moves excess stock from a slow branch to a busy one only when recovered value beats Dhaka van cost.",
    dhakaWorkflow: "Evaluates haversine transit cost and shelf-life window across all 12 Dhaka supermarket branches before proposing a transfer.",
  },
  circular: {
    category: "Circular Economy",
    title: "Circular Recovery Diversion",
    easyWords: "Routes edible surplus to NGOs/animal feed and 100% spoiled stock to biogas and compost instead of landfill.",
    dhakaWorkflow: "Tracks 8 Greater Dhaka partners, bio-energy (kWh), compost (kg), hauling cost saved, and ৳2–৳4/kg coordination fees.",
  },
  co2e: {
    category: "Climate Impact",
    title: "CO2e Avoided (UN FAOSTAT)",
    easyWords: "Greenhouse gas prevented by saving edible food and keeping spoiled organics out of Dhaka landfills.",
    dhakaWorkflow: "Combines 5.76 t from edible savings with ~2.85 t avoided landfill methane (~8.61 t total CO2e / 30 days).",
  },
  vision: {
    category: "Optical Quality Control",
    title: "Edge-First Vision Scanner",
    easyWords: "Fast on-device camera check that ignores natural brown peel on staples like potato, ginger, onion, and sofeda.",
    dhakaWorkflow: "Runs blur/glare/exposure checks in a Web Worker, crops via MediaPipe, and escalates borderline reads to Gemini/Groq.",
  },
  ask: {
    category: "Grounded Operations Assistant",
    title: "Ask ZeroSpoil (Voice + SSE)",
    easyWords: "English-only voice and chat assistant backed by live PostgreSQL stock queries and USDA FoodKeeper rules.",
    dhakaWorkflow: "Streams responses from Groq with automatic Gemini failover and inline source citations.",
  },
  reconciliation: {
    category: "Stock Integrity",
    title: "Universal Inventory Reconciliation",
    easyWords: "Opening + Received + Transfers In - Sold - Waste - Returns - Transfers Out = Expected Closing.",
    dhakaWorkflow: "Flags any branch whose physical count drifts from its ledger balance instead of hiding shrinkage.",
  },
  hitl: {
    category: "Operational Control",
    title: "Human-in-the-Loop (M-09)",
    easyWords: "Agents propose actions, but managers must click Approve or Reject before execution.",
    dhakaWorkflow: "Stamps approved_by_email in PostgreSQL on every dispatch, markdown, transfer, recovery route, and Telegram alert.",
  },
};
