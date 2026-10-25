import { MapLibreMap, Marker } from "maplibre-gl";
import { useEffect, useRef } from "react";
import { COLORS } from "./layers";
import { STYLE_URL } from "./setup";

interface Props {
  lat: number;
  lng: number;
  nearby: { id: string; lat: number; lng: number }[]; // likely duplicates, drawn smaller and grey
}

// The small map on the review screen: where the report is, and the reports like it nearby.
export function MiniMap({ lat, lng, nearby }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const nearbyKey = nearby.map((n) => n.id).join(",");

  useEffect(() => {
    const map = new MapLibreMap({
      container: container.current!,
      style: STYLE_URL,
      center: [lng, lat],
      zoom: 16,
      attributionControl: { compact: true },
    });
    for (const other of nearby) {
      const marker = new Marker({ color: COLORS.p1, scale: 0.7 }).setLngLat([other.lng, other.lat]).addTo(map);
      marker.getElement().title = other.id;
    }
    new Marker({ color: COLORS.accent }).setLngLat([lng, lat]).addTo(map);
    // MapLibre measures its box once; the review layout can still be settling then
    // (seen in a screenshot: only a narrow strip was drawn), so re-measure on every change.
    const resize = new ResizeObserver(() => map.resize());
    resize.observe(container.current!);
    return () => {
      resize.disconnect();
      map.remove();
    };
    // nearbyKey stands for nearby: a new array with the same reports should not rebuild the map.
  }, [lat, lng, nearbyKey]);

  const others = nearby.length ? `, with ${nearby.length} similar report${nearby.length > 1 ? "s" : ""} nearby in grey` : "";
  return <div className="mini-map" ref={container} role="img" aria-label={`Map of where the report is${others}`} />;
}
