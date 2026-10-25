import { Ajv2020 } from "ajv/dist/2020.js";
import addFormats from "ajv-formats";
import { beforeEach, describe, expect, it, vi } from "vitest";
import responseSchema from "../contract/triage.response.schema.json" with { type: "json" };
import seed from "../seed/zones.json" with { type: "json" };
import type { Point } from "../src/geo/zones.ts";
import { DEFAULT_SETTINGS, type Settings } from "../src/settings.ts";
import { triageReport, type TriageContext } from "../src/triage/triage.ts";
import type { AiRunner, TriageRequest } from "../src/triage/types.ts";

const zones = seed.zones.map((z) => ({ id: z.id, polygon: z.polygon as Point[] }));

const request: TriageRequest = {
  id: "r-0412",
  text: "Deep pothole by the bus stop, a scooter nearly fell",
  lat: 6.9147,
  lng: 79.873,
  reported_at: "2026-10-27T08:14:00+05:30",
  photo_url: null,
};

const goodOutput = { response: { type: "pothole", size: "medium", priority: 3, confidence: 0.9, reason: "Pothole" } };

function settingsWith(triage: Partial<Settings["triage"]>): Settings {
  return { ...DEFAULT_SETTINGS, triage: { ...DEFAULT_SETTINGS.triage, model_timeout_ms: 50, ...triage } };
}

function context(ai: AiRunner, triage: Partial<Settings["triage"]> = {}): TriageContext {
  return { ai, settings: settingsWith(triage), zones };
}

function fakeAi(...outputs: (() => Promise<unknown>)[]) {
  const run = vi.fn<AiRunner["run"]>();
  for (const output of outputs) run.mockImplementationOnce(output);
  return { run };
}

const validateContract = addFormats(new Ajv2020({ strict: false })).compile(responseSchema);

beforeEach(() => {
  vi.spyOn(console, "log").mockImplementation(() => {});
  vi.spyOn(console, "warn").mockImplementation(() => {});
});

describe("triageReport with a working model", () => {
  it("uses the model decision and routes it by the rules", async () => {
    const ai = fakeAi(async () => goodOutput);
    const result = await triageReport(request, context(ai));
    expect(result).toEqual({ id: "r-0412", ...goodOutput.response, zone: "Z-03", route: "publish", triaged_by: "model" });
  });

  it("routes by the rules even when the model says it is urgent", async () => {
    const ai = fakeAi(async () => ({ response: { ...goodOutput.response, priority: 5 } }));
    expect((await triageReport(request, context(ai))).route).toBe("needs_approval");
  });

  it("reads OpenAI-style output with JSON in a string (Gemma)", async () => {
    const content = "```json\n" + JSON.stringify(goodOutput.response) + "\n```";
    const ai = fakeAi(async () => ({ choices: [{ message: { content } }] }));
    expect((await triageReport(request, context(ai))).triaged_by).toBe("model");
  });
});

describe("triageReport falls back to the keyword rules", () => {
  it("when the model throws, after the allowed retries", async () => {
    const fail = async () => Promise.reject(new Error("allowance used up"));
    const ai = fakeAi(fail, fail);
    const result = await triageReport(request, context(ai, { model_retries: 1 }));
    expect(result.triaged_by).toBe("rules");
    expect(ai.run).toHaveBeenCalledTimes(2);
  });

  it("when the model hangs past its timeout", async () => {
    const hang = () => new Promise<never>(() => {});
    const ai = fakeAi(hang, hang);
    const started = Date.now();
    const result = await triageReport(request, context(ai, { model_timeout_ms: 30 }));
    expect(result.triaged_by).toBe("rules");
    expect(Date.now() - started).toBeLessThan(1000);
  });

  it("when the model returns values outside the allowed ones", async () => {
    const outputs = [
      { response: { ...goodOutput.response, priority: 9 } },
      { response: { ...goodOutput.response, type: "graffiti" } },
      { response: { ...goodOutput.response, confidence: 1.5 } },
      { response: { ...goodOutput.response, priority: 3.5 } },
      { response: "Sure! Here is my answer: priority 1" },
      { response: null },
    ];
    for (const output of outputs) {
      const ai = fakeAi(async () => output, async () => output);
      expect((await triageReport(request, context(ai))).triaged_by, JSON.stringify(output)).toBe("rules");
    }
  });

  it("when the model is switched off in settings, without calling it", async () => {
    const ai = fakeAi(async () => goodOutput);
    const result = await triageReport(request, context(ai, { model_enabled: false }));
    expect(result.triaged_by).toBe("rules");
    expect(ai.run).not.toHaveBeenCalled();
  });
});

describe("triageReport retries", () => {
  it("uses the retry when the first attempt fails", async () => {
    const ai = fakeAi(async () => Promise.reject(new Error("blip")), async () => goodOutput);
    const result = await triageReport(request, context(ai, { model_retries: 1 }));
    expect(result.triaged_by).toBe("model");
    expect(ai.run).toHaveBeenCalledTimes(2);
  });

  it("does not retry when there is not enough time left before the deadline", async () => {
    let clock = 0;
    const slowFailure = async () => {
      clock += 8000; // the first attempt used most of the 8.5 s budget
      throw new Error("slow failure");
    };
    const ai = fakeAi(slowFailure, async () => goodOutput);
    const result = await triageReport(request, { ...context(ai, { model_retries: 1 }), now: () => clock });
    expect(result.triaged_by).toBe("rules");
    expect(ai.run).toHaveBeenCalledTimes(1);
  });
});

describe("the triage contract", () => {
  it("matches the response schema for a model decision", async () => {
    const result = await triageReport(request, context(fakeAi(async () => goodOutput)));
    expect(validateContract(result), JSON.stringify(validateContract.errors)).toBe(true);
  });

  it("matches the response schema for a rules decision", async () => {
    const result = await triageReport(request, context(fakeAi(), { model_enabled: false }));
    expect(validateContract(result), JSON.stringify(validateContract.errors)).toBe(true);
  });

  it("keeps the reason within the schema limit", async () => {
    const ai = fakeAi(async () => ({ response: { ...goodOutput.response, reason: "x".repeat(500) } }));
    const result = await triageReport(request, context(ai));
    expect(result.reason.length).toBeLessThanOrEqual(200);
  });
});
