// Zone lookup: the zone a point falls in, or the nearest one when it falls in a gap.
// Points and polygons are [lng, lat]. Distances are planar, with longitude scaled
// by cos(latitude): accurate enough at city scale and simple to reason about.

export type Point = [number, number];

export interface ZoneShape {
  id: string;
  polygon: Point[];
}

export function isPointInPolygon([x, y]: Point, polygon: Point[]): boolean {
  let inside = false;
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
    const [xi, yi] = polygon[i];
    const [xj, yj] = polygon[j];
    const crosses = yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi;
    if (crosses) inside = !inside;
  }
  return inside;
}

function distanceToSegment(p: Point, a: Point, b: Point, lngScale: number): number {
  const [px, py] = [p[0] * lngScale, p[1]];
  const [ax, ay] = [a[0] * lngScale, a[1]];
  const [bx, by] = [b[0] * lngScale, b[1]];
  const dx = bx - ax;
  const dy = by - ay;
  const lengthSquared = dx * dx + dy * dy;
  const t = lengthSquared === 0 ? 0 : Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / lengthSquared));
  return Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
}

export function distanceToPolygon(point: Point, polygon: Point[]): number {
  if (isPointInPolygon(point, polygon)) return 0;
  const lngScale = Math.cos((point[1] * Math.PI) / 180);
  let nearest = Infinity;
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
    nearest = Math.min(nearest, distanceToSegment(point, polygon[j], polygon[i], lngScale));
  }
  return nearest;
}

export function findZone<Z extends ZoneShape>(lat: number, lng: number, zones: Z[]): Z {
  if (zones.length === 0) throw new Error("no zones configured");
  const point: Point = [lng, lat];
  let best = zones[0];
  let bestDistance = Infinity;
  for (const zone of zones) {
    const distance = distanceToPolygon(point, zone.polygon);
    if (distance < bestDistance) {
      best = zone;
      bestDistance = distance;
    }
  }
  return best;
}
