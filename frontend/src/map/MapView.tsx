import type { FeatureCollection, Point } from "geojson";
import {
  MapLibreMap,
  Marker,
  NavigationControl,
  type GeoJSONSource,
  type LngLatBoundsLike,
  type MapLayerMouseEvent,
  type MapMouseEvent,
  setWorkerUrl,
} from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import { useEffect, useRef, useState } from "react";
import type { CityConfig, PublicReport, Zone } from "../types";
import { CLUSTER_PROPERTIES, COLORS, REPORT_LAYERS, ZONE_LAYERS, reportFeatures, zoneFeatures } from "./layers";

// Vite's dependency pre-bundling breaks MapLibre's own worker URL, so point it at the file.
setWorkerUrl(workerUrl);

const STYLE_URL = "https://tiles.openfreemap.org/styles/dark";
const EMPTY: FeatureCollection = { type: "FeatureCollection", features: [] };
const ARRIVAL_MS = 1400;

export interface Pin {
  lat: number;
  lng: number;
}

interface Props {
  config: CityConfig;
  reports: PublicReport[];
  zones: Zone[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  picking: boolean;
  pin: Pin | null;
  onPick: (pin: Pin) => void;
  onReady?: (map: MapLibreMap) => void;
}

function source(map: MapLibreMap, id: string): GeoJSONSource | undefined {
  return map.getSource(id) as GeoJSONSource | undefined;
}

function addSourcesAndLayers(map: MapLibreMap) {
  map.addSource("zones", { type: "geojson", data: EMPTY });
  map.addSource("reports", {
    type: "geojson",
    data: EMPTY,
    cluster: true,
    clusterRadius: 44,
    clusterMaxZoom: 15,
    clusterProperties: CLUSTER_PROPERTIES as unknown as Record<string, [unknown, unknown]>,
  });
  map.addSource("selected", { type: "geojson", data: EMPTY });
  map.addSource("arrivals", { type: "geojson", data: EMPTY });
  [...ZONE_LAYERS, ...REPORT_LAYERS].forEach((layer) => map.addLayer(layer));
}

// A short ripple where new reports appear; the paint transition does the animation.
function playArrivals(map: MapLibreMap, arrivals: PublicReport[]) {
  source(map, "arrivals")?.setData(reportFeatures(arrivals));
  map.setPaintProperty("arrival", "circle-radius", 10);
  map.setPaintProperty("arrival", "circle-stroke-opacity", 0.9);
  requestAnimationFrame(() => {
    map.setPaintProperty("arrival", "circle-radius-transition", { duration: ARRIVAL_MS });
    map.setPaintProperty("arrival", "circle-stroke-opacity-transition", { duration: ARRIVAL_MS });
    map.setPaintProperty("arrival", "circle-radius", 32);
    map.setPaintProperty("arrival", "circle-stroke-opacity", 0);
  });
  setTimeout(() => source(map, "arrivals")?.setData(EMPTY), ARRIVAL_MS + 100);
}

export function MapView({ config, reports, zones, selectedId, onSelect, picking, pin, onPick, onReady }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const markerRef = useRef<Marker | null>(null);
  const seenIds = useRef<Set<string> | null>(null);
  const handlers = useRef({ onSelect, onPick, picking });
  handlers.current = { onSelect, onPick, picking };
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    const [[west, south], [east, north]] = config.map.bounds;
    const padding = 0.08;
    const map = new MapLibreMap({
      container: container.current!,
      style: STYLE_URL,
      center: config.map.center,
      zoom: config.map.zoom,
      maxBounds: [[west - padding, south - padding], [east + padding, north + padding]] as LngLatBoundsLike,
      attributionControl: { compact: true },
    });
    map.addControl(new NavigationControl({ showCompass: false }), "bottom-right");
    map.on("load", () => {
      addSourcesAndLayers(map);
      setLoaded(true);
      onReady?.(map);
    });
    map.on("click", "cluster", async (event: MapLayerMouseEvent) => {
      const feature = event.features?.[0];
      if (!feature || handlers.current.picking) return;
      const zoom = await source(map, "reports")!.getClusterExpansionZoom(feature.properties.cluster_id);
      map.easeTo({ center: (feature.geometry as Point).coordinates as [number, number], zoom });
    });
    map.on("click", "point", (event: MapLayerMouseEvent) => {
      if (handlers.current.picking) return;
      const id = event.features?.[0]?.properties.id;
      if (id) handlers.current.onSelect(id);
    });
    map.on("click", (event: MapMouseEvent) => {
      if (handlers.current.picking) handlers.current.onPick({ lat: event.lngLat.lat, lng: event.lngLat.lng });
    });
    for (const layer of ["cluster", "point"]) {
      map.on("mouseenter", layer, () => (map.getCanvas().style.cursor = "pointer"));
      map.on("mouseleave", layer, () => (map.getCanvas().style.cursor = ""));
    }
    mapRef.current = map;
    return () => map.remove();
    // The map is created once; later prop changes are applied by the effects below.
  }, []);

  useEffect(() => {
    if (loaded) source(mapRef.current!, "zones")?.setData(zoneFeatures(zones));
  }, [loaded, zones]);

  useEffect(() => {
    if (!loaded) return;
    const map = mapRef.current!;
    source(map, "reports")?.setData(reportFeatures(reports));
    const ids = new Set(reports.map((r) => r.id));
    if (seenIds.current) {
      const arrivals = reports.filter((r) => !seenIds.current!.has(r.id));
      if (arrivals.length > 0) playArrivals(map, arrivals);
    }
    seenIds.current = ids;
  }, [loaded, reports]);

  useEffect(() => {
    if (!loaded) return;
    const selected = reports.find((r) => r.id === selectedId);
    source(mapRef.current!, "selected")?.setData(selected ? reportFeatures([selected]) : EMPTY);
  }, [loaded, reports, selectedId]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    map.getCanvas().style.cursor = picking ? "crosshair" : "";
    if (!pin) {
      markerRef.current?.remove();
      markerRef.current = null;
      return;
    }
    if (!markerRef.current) {
      markerRef.current = new Marker({ color: COLORS.accent, draggable: true })
        .setLngLat([pin.lng, pin.lat])
        .addTo(map);
      markerRef.current.on("dragend", () => {
        const { lat, lng } = markerRef.current!.getLngLat();
        handlers.current.onPick({ lat, lng });
      });
    } else {
      markerRef.current.setLngLat([pin.lng, pin.lat]);
    }
  }, [pin, picking]);

  return (
    <div className="map" ref={container} role="region" aria-label="Map of reports. A list of the same reports is in the panel.">
      {!loaded && <div className="map-loading" aria-hidden="true" />}
    </div>
  );
}
