import type { FeatureCollection, Point, Polygon } from "geojson";
import type { ExpressionSpecification, LayerSpecification } from "maplibre-gl";
import type { PublicReport, Zone } from "../types";

export const COLORS = {
  accent: "#3d7bf2",
  paused: "#e0a43b",
  fixed: "#3fae7d",
  p5: "#ef4e4e",
  p4: "#f08a3c",
  p3: "#e0b43b",
  p2: "#5b8ff0",
  p1: "#8a93a3",
  ink: "#0e1116",
};

const FONT = ["Noto Sans Regular"];

function byPriority(property: ExpressionSpecification): ExpressionSpecification {
  return ["match", property, 5, COLORS.p5, 4, COLORS.p4, 3, COLORS.p3, 2, COLORS.p2, 1, COLORS.p1, COLORS.fixed];
}

export function reportFeatures(reports: PublicReport[]): FeatureCollection<Point> {
  return {
    type: "FeatureCollection",
    features: reports.map((r) => ({
      type: "Feature",
      geometry: { type: "Point", coordinates: [r.lng, r.lat] },
      properties: { id: r.id, priority: r.priority, fixed: r.status === "fixed" ? 1 : 0 },
    })),
  };
}

export function zoneFeatures(zones: Zone[]): FeatureCollection<Polygon> {
  return {
    type: "FeatureCollection",
    features: zones.map((z) => ({
      type: "Feature",
      geometry: { type: "Polygon", coordinates: [z.polygon] },
      properties: { id: z.id, label: z.status === "paused" ? `${z.name} · paused` : z.name, paused: z.status === "paused" ? 1 : 0 },
    })),
  };
}

// Clusters show their most urgent open report; a cluster of fixed reports only is green (0).
export const CLUSTER_PROPERTIES = {
  maxPriority: ["max", ["case", ["==", ["get", "fixed"], 1], 0, ["get", "priority"]]],
} as const;

const isCluster: ExpressionSpecification = ["has", "point_count"];
const isPoint: ExpressionSpecification = ["!", ["has", "point_count"]];
const pointColor: ExpressionSpecification = ["case", ["==", ["get", "fixed"], 1], COLORS.fixed, byPriority(["get", "priority"])];

export const ZONE_LAYERS: LayerSpecification[] = [
  {
    id: "zone-fill",
    type: "fill",
    source: "zones",
    paint: {
      "fill-color": ["case", ["==", ["get", "paused"], 1], COLORS.paused, COLORS.accent],
      "fill-opacity": ["case", ["==", ["get", "paused"], 1], 0.09, 0.05],
    },
  },
  {
    id: "zone-line",
    type: "line",
    source: "zones",
    filter: ["==", ["get", "paused"], 0],
    paint: { "line-color": COLORS.accent, "line-width": 1.2, "line-opacity": 0.55 },
  },
  {
    id: "zone-line-paused",
    type: "line",
    source: "zones",
    filter: ["==", ["get", "paused"], 1],
    paint: { "line-color": COLORS.paused, "line-width": 1.6, "line-opacity": 0.9, "line-dasharray": [2, 2] },
  },
  {
    id: "zone-label",
    type: "symbol",
    source: "zones",
    layout: { "text-field": ["get", "label"], "text-font": FONT, "text-size": 12, "text-letter-spacing": 0.04 },
    paint: {
      "text-color": ["case", ["==", ["get", "paused"], 1], COLORS.paused, "#9fb0c9"],
      "text-halo-color": COLORS.ink,
      "text-halo-width": 1.4,
    },
  },
];

export const REPORT_LAYERS: LayerSpecification[] = [
  {
    id: "cluster",
    type: "circle",
    source: "reports",
    filter: isCluster,
    paint: {
      "circle-color": byPriority(["get", "maxPriority"]),
      "circle-opacity": 0.88,
      "circle-radius": ["step", ["get", "point_count"], 15, 10, 19, 30, 24],
      "circle-stroke-color": COLORS.ink,
      "circle-stroke-width": 2,
    },
  },
  {
    id: "cluster-count",
    type: "symbol",
    source: "reports",
    filter: isCluster,
    layout: { "text-field": ["get", "point_count_abbreviated"], "text-font": FONT, "text-size": 12 },
    paint: { "text-color": COLORS.ink },
  },
  {
    id: "point",
    type: "circle",
    source: "reports",
    filter: isPoint,
    paint: {
      "circle-color": pointColor,
      "circle-opacity": ["case", ["==", ["get", "fixed"], 1], 0.7, 1],
      "circle-radius": 9,
      "circle-stroke-color": COLORS.ink,
      "circle-stroke-width": 1.5,
    },
  },
  {
    id: "point-priority",
    type: "symbol",
    source: "reports",
    filter: isPoint,
    layout: { "text-field": ["to-string", ["get", "priority"]], "text-font": FONT, "text-size": 11, "text-allow-overlap": true },
    paint: { "text-color": COLORS.ink },
  },
  {
    id: "selected",
    type: "circle",
    source: "selected",
    paint: { "circle-radius": 15, "circle-color": "rgba(0,0,0,0)", "circle-stroke-color": "#ffffff", "circle-stroke-width": 2 },
  },
  {
    id: "arrival",
    type: "circle",
    source: "arrivals",
    paint: { "circle-radius": 10, "circle-color": "rgba(0,0,0,0)", "circle-stroke-color": COLORS.accent, "circle-stroke-width": 2, "circle-stroke-opacity": 0.9 },
  },
];
