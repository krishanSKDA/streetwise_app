import { setWorkerUrl } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";

// Vite's dependency pre-bundling breaks MapLibre's own worker URL, so point it at the file.
setWorkerUrl(workerUrl);

export const STYLE_URL = "https://tiles.openfreemap.org/styles/dark";
