import { type FormEvent, type InputHTMLAttributes, type ReactNode, useEffect, useId, useState } from "react";
import { errorDetails, errorMessage } from "../../api";
import { ErrorState, Skeleton } from "../../components/bits";
import { PRIORITY_NAMES } from "../../format";
import { staffApi } from "../staffApi";
import type { Settings } from "../types";

type OnSaved = (settings: Settings) => void;

// One form per group of settings, so a mistake in one group never blocks saving another.
function Section({ title, hint, changes, onSaved, children }: {
  title: string;
  hint?: string;
  changes: () => Partial<Settings>;
  onSaved: OnSaved;
  children: ReactNode;
}) {
  const id = useId();
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);
  const [saved, setSaved] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setErrors([]);
    setSaved(false);
    try {
      onSaved(await staffApi.saveSettings(changes()));
      setSaved(true);
    } catch (error) {
      setErrors(errorDetails(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="settings-section" onSubmit={submit} aria-labelledby={id}>
      <h2 id={id}>{title}</h2>
      {hint && <p className="muted small">{hint}</p>}
      {children}
      {errors.length > 0 && <ul className="form-errors" role="alert">{errors.map((e) => <li key={e}>{e}</li>)}</ul>}
      <div className="button-row">
        <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Save"}</button>
        {saved && <span className="saved" role="status">Saved. In use from the next request.</span>}
      </div>
    </form>
  );
}

function TextField({ label, value, onChange, ...rest }: {
  label: string;
  value: string;
  onChange: (value: string) => void;
} & Omit<InputHTMLAttributes<HTMLInputElement>, "value" | "onChange">) {
  const id = useId();
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input id={id} type="text" value={value} onChange={(e) => onChange(e.target.value)} {...rest} />
    </div>
  );
}

function CitySection({ settings, onSaved }: { settings: Settings; onSaved: OnSaved }) {
  const [city, setCity] = useState(settings.city);
  const [metrics, setMetrics] = useState(settings.metrics);
  const setMetric = (key: keyof Settings["metrics"]) => (value: string) => setMetrics({ ...metrics, [key]: value });
  return (
    <Section title="City and counter names" hint="The counters on the public map." onSaved={onSaved}
      changes={() => ({ city, metrics })}>
      <TextField label="City" value={city} onChange={setCity} maxLength={60} />
      <TextField label="Open reports counter" value={metrics.open} onChange={setMetric("open")} maxLength={60} />
      <TextField label="Fixed in 30 days counter" value={metrics.fixed_30d} onChange={setMetric("fixed_30d")} maxLength={60} />
      <TextField label="Fixed in total counter" value={metrics.fixed_total} onChange={setMetric("fixed_total")} maxLength={60} />
    </Section>
  );
}

function RulesSection({ settings, onSaved }: { settings: Settings; onSaved: OnSaved }) {
  const [priority, setPriority] = useState(settings.rules.approval_priority_at_or_above);
  const [confidence, setConfidence] = useState(String(settings.rules.approval_confidence_below));
  const [rejectTypes, setRejectTypes] = useState(settings.rules.reject_types);
  const toggle = (key: string) =>
    setRejectTypes(rejectTypes.includes(key) ? rejectTypes.filter((t) => t !== key) : [...rejectTypes, key]);
  return (
    <Section title="Routing rules" onSaved={onSaved}
      hint="Fixed rules decide what goes to a person, not the AI. Rejected types are checked first, then priority, then confidence."
      changes={() => ({ rules: { approval_priority_at_or_above: priority, approval_confidence_below: Number(confidence), reject_types: rejectTypes } })}>
      <div className="field">
        <label htmlFor="rule-priority">Send to a person at priority</label>
        <select id="rule-priority" value={priority} onChange={(e) => setPriority(Number(e.target.value))}>
          {[1, 2, 3, 4, 5].map((p) => <option key={p} value={p}>{p} or more ({PRIORITY_NAMES[p]})</option>)}
        </select>
      </div>
      <div className="field">
        <label htmlFor="rule-confidence">Send to a person when the AI's confidence is below (0 to 1)</label>
        <input id="rule-confidence" type="number" min={0} max={1} step={0.05} value={confidence}
          onChange={(e) => setConfidence(e.target.value)} />
      </div>
      <fieldset className="field">
        <legend>Reject these types (a person can restore them)</legend>
        {settings.report_types.map((t) => (
          <label key={t.key} className="check">
            <input type="checkbox" checked={rejectTypes.includes(t.key)} onChange={() => toggle(t.key)} /> {t.label}
          </label>
        ))}
      </fieldset>
    </Section>
  );
}

function TypesSection({ settings, onSaved }: { settings: Settings; onSaved: OnSaved }) {
  const [types, setTypes] = useState(settings.report_types);
  const update = (index: number, change: Partial<Settings["report_types"][number]>) =>
    setTypes(types.map((t, i) => (i === index ? { ...t, ...change } : t)));
  return (
    <Section title="Report types" onSaved={onSaved} changes={() => ({ report_types: types })}
      hint="The AI chooses from these. A key is stored on each report, so change labels freely but keys with care.">
      <ul className="edit-list">
        {types.map((t, index) => (
          <li key={index}>
            <input aria-label={`Type ${index + 1} key`} type="text" value={t.key} className="mono"
              onChange={(e) => update(index, { key: e.target.value })} />
            <input aria-label={`Type ${index + 1} label`} type="text" value={t.label}
              onChange={(e) => update(index, { label: e.target.value })} />
            <button type="button" className="btn btn-small" aria-label={`Remove ${t.label || "type"}`}
              onClick={() => setTypes(types.filter((_, i) => i !== index))}>Remove</button>
          </li>
        ))}
      </ul>
      <button type="button" className="btn btn-small" onClick={() => setTypes([...types, { key: "", label: "" }])}>Add a type</button>
    </Section>
  );
}

function SizesSection({ settings, onSaved }: { settings: Settings; onSaved: OnSaved }) {
  const [sizes, setSizes] = useState(settings.sizes);
  return (
    <Section title="Size names" onSaved={onSaved} changes={() => ({ sizes })}>
      <ul className="edit-list">
        {sizes.map((size, index) => (
          <li key={index}>
            <input aria-label={`Size ${index + 1}`} type="text" value={size} className="mono"
              onChange={(e) => setSizes(sizes.map((s, i) => (i === index ? e.target.value : s)))} />
            <button type="button" className="btn btn-small" aria-label={`Remove ${size || "size"}`}
              onClick={() => setSizes(sizes.filter((_, i) => i !== index))}>Remove</button>
          </li>
        ))}
      </ul>
      <button type="button" className="btn btn-small" onClick={() => setSizes([...sizes, ""])}>Add a size</button>
    </Section>
  );
}

function MapSection({ settings, onSaved }: { settings: Settings; onSaved: OnSaved }) {
  const { center, zoom, bounds } = settings.map;
  const [values, setValues] = useState({
    lng: String(center[0]), lat: String(center[1]), zoom: String(zoom),
    west: String(bounds[0][0]), south: String(bounds[0][1]), east: String(bounds[1][0]), north: String(bounds[1][1]),
  });
  const field = (key: keyof typeof values, label: string) => (
    <TextField label={label} value={values[key]} inputMode="decimal" onChange={(value) => setValues({ ...values, [key]: value })} />
  );
  const n = (key: keyof typeof values) => Number(values[key]);
  return (
    <Section title="Map area" onSaved={onSaved} hint="Where the public map opens, and the area reports must fall in."
      changes={() => ({ map: { center: [n("lng"), n("lat")], zoom: n("zoom"), bounds: [[n("west"), n("south")], [n("east"), n("north")]] } })}>
      <div className="field-grid">
        {field("lng", "Centre longitude")}
        {field("lat", "Centre latitude")}
        {field("zoom", "Zoom")}
        {field("west", "West edge (longitude)")}
        {field("south", "South edge (latitude)")}
        {field("east", "East edge (longitude)")}
        {field("north", "North edge (latitude)")}
      </div>
    </Section>
  );
}

function AiSection({ settings, onSaved }: { settings: Settings; onSaved: OnSaved }) {
  const [triage, setTriage] = useState(settings.triage);
  return (
    <Section title="AI model" onSaved={onSaved} changes={() => ({ triage })}
      hint="Switched off, keyword rules sort every report and the result says triaged_by: rules.">
      <label className="check">
        <input type="checkbox" checked={triage.model_enabled}
          onChange={(e) => setTriage({ ...triage, model_enabled: e.target.checked })} /> Use the AI model
      </label>
      <TextField label="Workers AI model" value={triage.model} className="mono"
        onChange={(model) => setTriage({ ...triage, model })} />
      <div className="field-grid">
        <div className="field">
          <label htmlFor="ai-timeout">Timeout per try (ms)</label>
          <input id="ai-timeout" type="number" min={500} max={7000} step={100} value={triage.model_timeout_ms}
            onChange={(e) => setTriage({ ...triage, model_timeout_ms: Number(e.target.value) })} />
        </div>
        <div className="field">
          <label htmlFor="ai-retries">Retries</label>
          <select id="ai-retries" value={triage.model_retries}
            onChange={(e) => setTriage({ ...triage, model_retries: Number(e.target.value) })}>
            {[0, 1, 2].map((r) => <option key={r} value={r}>{r}</option>)}
          </select>
        </div>
      </div>
    </Section>
  );
}

export function SettingsPage() {
  const [settings, setSettings] = useState<Settings | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => staffApi.settings().then(setSettings).catch((reason) => setError(errorMessage(reason)));
  useEffect(() => {
    load();
  }, []);

  return (
    <>
      <header className="staff-head">
        <h1>Settings</h1>
        <p className="muted">Stored in the database, not in code. Changes need no redeploy.</p>
      </header>
      {!settings && !error && <Skeleton lines={4} />}
      {error && !settings && <ErrorState message={error} onRetry={load} />}
      {settings && (
        <div className="settings-grid">
          <RulesSection settings={settings} onSaved={setSettings} />
          <TypesSection settings={settings} onSaved={setSettings} />
          <SizesSection settings={settings} onSaved={setSettings} />
          <CitySection settings={settings} onSaved={setSettings} />
          <MapSection settings={settings} onSaved={setSettings} />
          <AiSection settings={settings} onSaved={setSettings} />
        </div>
      )}
    </>
  );
}
