// The fallback when the model is off, slow or wrong: keyword rules that produce the
// same Decision shape. Keywords include common Sinhala and Tamil words written in
// English letters (wathura = water, kunu = rubbish, eka = "the", thanni = water...).

import type { Decision } from "./types.ts";

type IssueType = "pothole" | "street_light" | "flooding" | "rubbish";

const TYPE_KEYWORDS: Record<IssueType, string[]> = {
  pothole: [
    "pothole", "pot hole", "crack", "road broken", "broken road", "road eka", "bump", "dip in the road",
    "uneven", "manhole", "sinkhole", "collapsed", "cave in", "railing", "pavement", "footpath broken",
    "asphalt", "tarmac", "road surface", "wala", "kuzhi", "patch",
  ],
  street_light: [
    "street light", "streetlight", "lamp", "light out", "lights out", "lights on", "light is out",
    "bulb", "flicker", "dark", "dim", "lamp post", "live wire", "sparking", "pole", "pahana",
    "vilakku", "light stays on", "light on all day",
  ],
  flooding: [
    "flood", "water", "wathura", "thanni", "drain", "gully", "underpass filling", "waterlogged",
    "water logged", "overflowing canal", "canal overflow", "storm drain", "grate", "rain", "wet",
    "stagnant", "puddle", "submerged", "bokku",
  ],
  rubbish: [
    "rubbish", "garbage", "trash", "litter", "bin", "dump", "dumped", "waste", "bags", "mattress",
    "burning", "smoke", "broken glass", "glass", "nails", "scrap", "rotting", "rats", "kunu", "kuppai",
    "debris", "left a", "fly tipping", "carcass", "dead dog", "dead animal",
  ],
};

// A stronger signal wins when keywords from two types appear ("pothole filled with water").
const PRIMARY_KEYWORDS: Record<IssueType, string[]> = {
  pothole: ["pothole", "manhole", "road eka", "crack", "railing", "collapsed"],
  street_light: ["street light", "streetlight", "lamp", "live wire", "bulb"],
  flooding: ["flood", "wathura", "storm drain", "underpass filling", "grate", "drain"],
  rubbish: ["rubbish", "garbage", "kunu", "kuppai", "dumped", "burning", "nails", "broken glass"],
};

const PRIORITY_5 = [
  "live wire", "sparking", "electrocut", "collapsed", "cave in", "fallen pole", "pole fell", "cannot cross",
  "can't cross", "impassable", "stalled", "trapped", "stuck in", "waist deep", "knee deep", "chest deep",
  "drop of", "railing missing", "missing a section", "manhole cover missing", "cover missing", "open hole",
  "road blocked", "main road blocked", "grate missing", "fallen tree", "fire",
];

const PRIORITY_4 = [
  "nearly", "almost", "near miss", "accident", "school", "hospital", "clinic", "bus stop", "bus stand",
  "bus halt", "children", "kids", "rising", "toward homes", "towards homes", "toward the houses",
  "next to the houses", "into houses", "smoke", "burning", "ambulance", "nails", "injur", "patients",
  "all out",
];

const PRIORITY_3 = [
  "busy", "junction", "roundabout", "main road", "rats", "overflowing", "week", "weeks", "underpass",
  "motorbikes", "three wheelers", "swerving", "braking", "market", "steps", "broken glass", "rotting",
];

const PRIORITY_1 = [
  "cosmetic", "still on", "still working", "but still", "slightly", "little", "only noticeable",
  "stays on all day", "wasting power", "chair", "lid broken", "faded", "minor",
];

const LARGE_HINTS = ["whole road", "entire", "all out", "market", "full", "cannot cross", "stalled", "drop of"];
const SMALL_HINTS = ["one ", "single", "small", "little", "slightly", "a chair", "lid", "lamp at", "light at"];

function normalise(text: string): string {
  return text.toLowerCase().replace(/\s+/g, " ");
}

function countMatches(text: string, keywords: string[]): number {
  return keywords.filter((keyword) => text.includes(keyword)).length;
}

function hasAny(text: string, keywords: string[]): boolean {
  return keywords.some((keyword) => text.includes(keyword));
}

function scoreTypes(text: string): { type: IssueType; score: number }[] {
  return (Object.keys(TYPE_KEYWORDS) as IssueType[])
    .map((type) => ({
      type,
      score: countMatches(text, TYPE_KEYWORDS[type]) + 2 * countMatches(text, PRIMARY_KEYWORDS[type]),
    }))
    .sort((a, b) => b.score - a.score);
}

function pickPriority(text: string): number {
  if (hasAny(text, PRIORITY_5)) return 5;
  if (hasAny(text, PRIORITY_4)) return 4;
  if (hasAny(text, PRIORITY_1)) return 1;
  if (hasAny(text, PRIORITY_3)) return 3;
  return 2;
}

function pickSize(text: string, priority: number): string {
  if (priority === 5 || hasAny(text, LARGE_HINTS)) return "large";
  if (hasAny(text, SMALL_HINTS) || priority === 1) return "small";
  return "medium";
}

// Confidence reflects how clear the keyword evidence is, and stays modest: a keyword
// match is weaker evidence than a model reading, so unclear cases go to a person.
function pickConfidence(best: number, runnerUp: number): number {
  if (best >= 3 && best - runnerUp >= 2) return 0.75;
  if (best - runnerUp >= 1) return 0.6;
  return 0.45;
}

export function classifyByRules(rawText: string): Decision {
  const text = normalise(rawText);
  const [best, runnerUp] = scoreTypes(text);

  if (best.score === 0) {
    return {
      type: "not_relevant",
      size: "small",
      priority: 1,
      confidence: 0.5,
      reason: "No maintenance keywords found (keyword rules)",
    };
  }

  const priority = pickPriority(text);
  return {
    type: best.type,
    size: pickSize(text, priority),
    priority,
    confidence: pickConfidence(best.score, runnerUp.score),
    reason: `Matched ${best.type.replace("_", " ")} keywords, priority ${priority} (keyword rules)`,
  };
}
