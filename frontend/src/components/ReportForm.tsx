import { useState, type FormEvent } from "react";
import { ApiError, api, errorMessage } from "../api";
import type { Pin } from "../map/MapView";
import { checkPhoto, shrinkPhoto } from "../photo";
import type { CityConfig, CreatedReport } from "../types";
import { PausedNotice } from "./ZoneNotices";

const MIN_TEXT = 10;
const MAX_TEXT = 500;
const LOCATION_TIMEOUT_MS = 10000;

interface Props {
  config: CityConfig;
  pin: Pin | null;
  onPin: (pin: Pin) => void;
  pinAtMapCentre: () => void;
  onDone: () => void;
}

function insideCity(pin: Pin, bounds: CityConfig["map"]["bounds"]): boolean {
  const [[west, south], [east, north]] = bounds;
  return pin.lat >= south && pin.lat <= north && pin.lng >= west && pin.lng <= east;
}

function textProblem(text: string): string | null {
  const length = text.trim().length;
  if (length < MIN_TEXT) return `Please describe the problem in at least ${MIN_TEXT} characters`;
  if (length > MAX_TEXT) return `Please keep it to ${MAX_TEXT} characters or fewer`;
  return null;
}

export function ReportForm({ config, pin, onPin, pinAtMapCentre, onDone }: Props) {
  const [text, setText] = useState("");
  const [photo, setPhoto] = useState<{ name: string; dataUrl: string } | null>(null);
  const [problems, setProblems] = useState<Record<string, string>>({});
  const [serverProblems, setServerProblems] = useState<string[]>([]);
  const [locating, setLocating] = useState(false);
  const [sending, setSending] = useState(false);
  const [created, setCreated] = useState<CreatedReport | null>(null);

  const pinProblem = !pin ? "Tap the map where the problem is, or use your location" : !insideCity(pin, config.map.bounds) ? "The pin must be inside the city area" : null;

  function useMyLocation() {
    if (!navigator.geolocation) {
      setProblems((p) => ({ ...p, pin: "Your browser cannot share your location. Tap the map instead." }));
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setLocating(false);
        const found = { lat: position.coords.latitude, lng: position.coords.longitude };
        if (insideCity(found, config.map.bounds)) {
          onPin(found);
          setProblems(({ pin: _, ...rest }) => rest);
        } else {
          setProblems((p) => ({ ...p, pin: `You seem to be outside ${config.city}. Tap the map instead.` }));
        }
      },
      () => {
        setLocating(false);
        setProblems((p) => ({ ...p, pin: "Could not get your location. Tap the map instead." }));
      },
      { timeout: LOCATION_TIMEOUT_MS, enableHighAccuracy: true },
    );
  }

  async function choosePhoto(file: File | undefined) {
    if (!file) {
      setPhoto(null);
      return;
    }
    const problem = checkPhoto(file);
    if (problem) {
      setPhoto(null);
      setProblems((p) => ({ ...p, photo: problem }));
      return;
    }
    setProblems(({ photo: _, ...rest }) => rest);
    setPhoto({ name: file.name, dataUrl: await shrinkPhoto(file) });
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found: Record<string, string> = {};
    if (pinProblem) found.pin = pinProblem;
    const writing = textProblem(text);
    if (writing) found.text = writing;
    setProblems(found);
    setServerProblems([]);
    if (Object.keys(found).length > 0 || !pin) return;

    setSending(true);
    try {
      setCreated(await api.createReport({ text: text.trim(), lat: pin.lat, lng: pin.lng, photo: photo?.dataUrl ?? null }));
    } catch (error) {
      setServerProblems(error instanceof ApiError && error.details.length > 0 ? error.details : [errorMessage(error)]);
    } finally {
      setSending(false);
    }
  }

  if (created) return <Received report={created} onDone={onDone} />;

  return (
    <form className="report-form" onSubmit={submit} noValidate aria-labelledby="form-title">
      <h2 id="form-title">Report a problem</h2>
      <p className="muted">No account needed. It takes under a minute.</p>

      <fieldset className="field">
        <legend>1. Where is it?</legend>
        <p className={pin ? "pin-set" : "muted"}>
          {pin ? `Pin placed at ${pin.lat.toFixed(5)}, ${pin.lng.toFixed(5)}. Drag it or tap the map to move it.` : "Tap the map where the problem is."}
        </p>
        <div className="row">
          <button type="button" className="btn btn-small" onClick={useMyLocation} disabled={locating}>
            {locating ? "Finding you…" : "Use my location"}
          </button>
          <button type="button" className="btn btn-small" onClick={pinAtMapCentre}>
            Pin the map centre
          </button>
        </div>
        {problems.pin && <p className="field-error" role="alert">{problems.pin}</p>}
      </fieldset>

      <div className="field">
        <label htmlFor="report-text">2. What do you see?</label>
        <textarea
          id="report-text"
          rows={4}
          maxLength={MAX_TEXT + 50}
          value={text}
          onChange={(e) => setText(e.target.value)}
          aria-describedby="report-text-help"
          aria-invalid={Boolean(problems.text)}
          placeholder="For example: deep pothole by the bus stop, scooters swerving around it"
        />
        <p id="report-text-help" className={`counter ${text.trim().length > MAX_TEXT ? "over" : ""}`}>
          {text.trim().length} / {MAX_TEXT} characters, at least {MIN_TEXT}
        </p>
        {problems.text && <p className="field-error" role="alert">{problems.text}</p>}
      </div>

      <div className="field">
        <label htmlFor="report-photo">3. Add a photo (optional)</label>
        <input id="report-photo" type="file" accept="image/jpeg,image/png" onChange={(e) => choosePhoto(e.target.files?.[0])} />
        <p className="muted small">JPG or PNG, up to 5 MB.{photo && ` Ready: ${photo.name}`}</p>
        {problems.photo && <p className="field-error" role="alert">{problems.photo}</p>}
      </div>

      {serverProblems.length > 0 && (
        <ul className="form-errors" role="alert">
          {serverProblems.map((problem) => <li key={problem}>{problem}</li>)}
        </ul>
      )}

      <div className="row">
        <button type="submit" className="btn btn-primary" disabled={sending}>
          {sending ? "Sending…" : "Send report"}
        </button>
        <button type="button" className="btn" onClick={onDone} disabled={sending}>
          Cancel
        </button>
      </div>
    </form>
  );
}

const NEXT_STEP: Record<string, string> = {
  published: "It is on the public map now.",
  needs_review: "A staff member will check it before it appears on the public map.",
  rejected: "It does not look like a maintenance problem, so it will not appear on the map. A staff member can still restore it.",
};

function Received({ report, onDone }: { report: CreatedReport; onDone: () => void }) {
  const link = `${window.location.origin}${report.follow_url}`;
  const [copied, setCopied] = useState(false);
  return (
    <section className="received" aria-labelledby="received-title">
      <h2 id="received-title" tabIndex={-1} ref={(el) => el?.focus()}>Report received</h2>
      <p className="received-id">
        Your report number is <strong className="mono">{report.id}</strong>
      </p>
      <p>{NEXT_STEP[report.status] ?? "We will keep you posted on the follow page."}</p>
      {report.zone.status === "paused" && <PausedNotice zone={report.zone} />}
      <p className="muted">Keep this private link to follow your report. Anyone with it can see the report's progress.</p>
      <div className="follow-link">
        <input readOnly value={link} aria-label="Your private follow link" onFocus={(e) => e.target.select()} />
        <button
          type="button"
          className="btn btn-small"
          onClick={() => navigator.clipboard.writeText(link).then(() => setCopied(true))}
        >
          {copied ? "Copied" : "Copy"}
        </button>
      </div>
      <div className="row">
        <a className="btn btn-primary" href={report.follow_url}>Open the follow page</a>
        <button type="button" className="btn" onClick={onDone}>Back to the map</button>
      </div>
    </section>
  );
}
