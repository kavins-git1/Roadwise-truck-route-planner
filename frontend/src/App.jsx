import { useCallback, useEffect, useRef, useState } from 'react'
import {
  ArrowDownUp, ArrowRight, CalendarDays, Check, ChevronDown, Clock3, CloudSun,
  Compass, Droplets, Flag, Layers3, MapPin, MoveRight, Navigation, Pause, Play,
  Route, ShieldCheck, Snowflake, Truck, Weight, Wind, X,
} from 'lucide-react'
import TripMap from './TripMap.jsx'
import { recoverWeather } from './weather.js'
import { duration, localInput, localTime, miles, riskColor, riskLabel, ROUTE_COLORS } from './format.js'

const SAMPLE = { origin: 'Denver, CO', destination: 'Albuquerque, NM', load: '38000', spacing: 25 }
const initialForm = () => ({ ...SAMPLE, departure: localInput(new Date(Date.now() + 3_600_000)) })
const SPACING = [10, 25, 50]
const TIME_ZONE = Intl.DateTimeFormat().resolvedOptions().timeZone.replaceAll('_', ' ')

function RiskBadge({ risk }) {
  return <span className="risk-badge" style={{ '--risk': riskColor(risk) }}>{riskLabel(risk)}</span>
}

function TripForm({ form, setForm, loading, onAnalyze, onExample }) {
  const field = name => ({
    value: form[name],
    onChange: event => setForm(previous => ({ ...previous, [name]: event.target.value })),
  })
  return (
    <section className="panel trip-form" aria-labelledby="trip-title">
      <div className="panel-heading">
        <div className="heading-icon"><Route size={20} strokeWidth={2.1} /></div>
        <div><h2 id="trip-title">Trip details</h2><p>Set your route and departure.</p></div>
      </div>
      <form onSubmit={onAnalyze}>
        <div className="locations">
          <label className="field">
            <span>Origin</span>
            <div className="input-wrap"><MapPin size={17} />
              <input required minLength={2} maxLength={120} placeholder="City, state" {...field('origin')} />
            </div>
          </label>
          <button
            className="swap-button" type="button" title="Swap origin and destination" aria-label="Swap origin and destination"
            onClick={() => setForm(previous => ({ ...previous, origin: previous.destination, destination: previous.origin }))}
          ><ArrowDownUp size={15} /></button>
          <label className="field">
            <span>Destination</span>
            <div className="input-wrap"><Flag size={17} />
              <input required minLength={2} maxLength={120} placeholder="City, state" {...field('destination')} />
            </div>
          </label>
        </div>
        <div className="field-grid">
          <label className="field">
            <span>Departure time</span>
            <div className="input-wrap icon-optional"><CalendarDays size={16} />
              <input required type="datetime-local" aria-describedby="time-zone" {...field('departure')} />
            </div>
          </label>
          <label className="field">
            <span>Load weight</span>
            <div className="input-wrap"><Weight size={16} />
              <input required type="number" min="0" max="250000" step="any" {...field('load')} />
              <span className="unit">lb</span>
            </div>
          </label>
        </div>
        <p className="time-zone" id="time-zone">Times shown in {TIME_ZONE}</p>
        <fieldset className="spacing">
          <legend>Checkpoint interval</legend>
          <div className="segmented">
            {SPACING.map(value => (
              <label key={value}><input type="radio" name="spacing" value={value} checked={form.spacing === value}
                onChange={() => setForm(previous => ({ ...previous, spacing: value }))} /><span>{value} mi</span></label>
            ))}
          </div>
        </fieldset>
        <button className="analyze" type="submit" disabled={loading}>
          {loading ? <span className="spinner" /> : <Navigation size={16} />}
          {loading ? 'Analyzing trip…' : 'Analyze trip'}<ArrowRight size={17} className="analyze-arrow" />
        </button>
        <button className="sample-button" type="button" disabled={loading} onClick={onExample}>Load example trip</button>
      </form>
    </section>
  )
}

function RouteOptions({ trip, activeId, onSelect }) {
  if (!trip) return null
  return (
    <section className="panel comparisons" aria-labelledby="route-options">
      <div className="comparison-heading">
        <h2 id="route-options">Route options</h2><span>{trip.routes.length} of 3 routes</span>
      </div>
      {trip.routes.length < 3 && <p className="route-warning" role="status">Fewer than three distinct truck routes were available. Results cover the options shown.</p>}
      {!trip.recommended && <p className="route-warning" role="status">No recommendation. Every option has a No Travel segment or incomplete forecast coverage.</p>}
      <div className="route-list">
        {trip.routes.map(route => {
          const recommended = route.id === trip.recommended
          const blocked = route.risk_miles.no_travel > 0
          const incomplete = route.risk_miles.unknown > 0
          const riskStatus = blocked ? 'No Travel' : incomplete ? 'Incomplete' : null
          return (
            <button className={`route-card ${route.id === activeId ? 'active' : ''}`} key={route.id}
              type="button" aria-pressed={route.id === activeId} onClick={() => onSelect(route.id)}>
              <span className="route-title">
                <span className="route-dot" style={{ background: ROUTE_COLORS[Number(route.id) - 1] }} />
                <strong>{route.name}</strong>
                {recommended && <span className="recommendation"><Check size={12} /> Recommended</span>}
                {riskStatus && <span className="blocked-label">{riskStatus}</span>}
              </span>
              <span className="route-stats"><span><Clock3 size={13} /> {duration(route.duration_seconds)}</span>
                <span>{miles(route.miles)} mi</span><span>ETA {localTime(route.arrival, true)}</span></span>
              <span className="route-risk-row">
                <span><i style={{ background: riskColor(3) }} /> {miles(route.risk_miles.severe)} severe mi</span>
                <span><i style={{ background: riskColor(2) }} /> {miles(route.risk_miles.high)} high mi</span>
                {route.average_risk != null && !incomplete && <span title="Distance-weighted average risk, 0 to 4">Avg {route.average_risk.toFixed(2)}/4</span>}
                {blocked && <span><i style={{ background: riskColor(4) }} /> {miles(route.risk_miles.no_travel)} blocked mi</span>}
                {incomplete && <span>{miles(route.risk_miles.unknown)} unknown mi</span>}
              </span>
            </button>
          )
        })}
      </div>
    </section>
  )
}

function Forecast({ trip, enabled, setEnabled, hour, setHour, playing, setPlaying }) {
  const forecastTime = new Date(new Date(trip.forecast_start).getTime() + hour * 3_600_000)
  return (
    <section className="forecast" aria-labelledby="forecast-heading">
      <div className="forecast-head">
        <div className="forecast-title"><span className="heading-icon weather-icon"><CloudSun size={20} /></span>
          <div><h2 id="forecast-heading">Corridor forecast</h2><p>{localTime(forecastTime, true)} · Hour +{hour}</p></div>
        </div>
        <button className="layer-toggle" type="button" aria-pressed={enabled} onClick={() => {
          setEnabled(!enabled)
          if (enabled) setPlaying(false)
        }}><Layers3 size={15} /><span>Heatmap</span><span className="switch"><i /></span></button>
      </div>
      <div className="timeline">
        <button type="button" className="play" aria-label={playing ? 'Pause forecast' : 'Play forecast'}
          onClick={() => {
            if (hour === trip.forecast_hours) setHour(0)
            setEnabled(true)
            setPlaying(!playing)
          }}>{playing ? <Pause size={15} fill="currentColor" /> : <Play size={15} fill="currentColor" />}</button>
        <div className="track">
          <input type="range" min="0" max={trip.forecast_hours} step="1" value={hour}
            aria-label="Corridor forecast hour" aria-valuetext={`Hour plus ${hour}, ${localTime(forecastTime, true)}`}
            style={{ '--progress': `${100 * hour / trip.forecast_hours}%` }}
            onChange={event => { setPlaying(false); setEnabled(true); setHour(Number(event.target.value)) }} />
          <div className="ticks"><span>Now</span><span>+12h</span><span>+24h</span><span>+36h</span><span>+48h</span></div>
        </div>
      </div>
    </section>
  )
}

function CheckpointDetails({ point, onClose }) {
  const measures = [
    { icon: Wind, label: 'Wind', value: point.wind, unit: 'mph', precision: 1 },
    { icon: Droplets, label: 'Rain', value: point.rain, unit: 'in/hr', precision: 2 },
    { icon: Snowflake, label: 'Snow', value: point.snow, unit: 'in/hr', precision: 2 },
  ]
  return (
    <div className="point-inspector" aria-label="Selected checkpoint">
      <div><strong>Mile {miles(point.mile)}</strong><p>ETA {localTime(point.eta, true)}</p></div>
      <RiskBadge risk={point.risk} />
      <div className="point-readings">{measures.map(({ icon: Icon, label, value, unit, precision }) => (
        <span key={label} title={label}><Icon size={15} /> {value == null ? 'Unknown' : `${value.toFixed(precision)} ${unit}`}</span>
      ))}</div>
      {point.risk !== 0 && <p className="point-reason">{point.factors.join(' · ')}</p>}
      <button type="button" className="close-point" onClick={onClose} aria-label="Close checkpoint details"><X size={16} /></button>
    </div>
  )
}

function CheckpointList({ route, selectedId, onSelect }) {
  if (!route) return null
  return (
    <details className="panel checkpoint-list">
      <summary><span><MapPin size={17} /> {route.name} checkpoints <small>{route.checkpoints.length}</small></span><ChevronDown size={17} /></summary>
      <div className="table-scroll">
        <table>
          <thead><tr><th scope="col">Mile</th><th scope="col">Arrival</th><th scope="col">Wind</th>
            <th scope="col">Rain</th><th scope="col">Snow</th><th scope="col">Risk</th></tr></thead>
          <tbody>{route.checkpoints.map(point => (
            <tr key={point.id} className={point.id === selectedId ? 'point-selected' : undefined}>
              <td><button type="button" onClick={() => onSelect(route.id, point.id)}>{miles(point.mile)} mi</button></td>
              <td>{localTime(point.eta, true)}</td>
              <td>{point.wind == null ? 'Unknown' : `${point.wind.toFixed(1)} mph`}</td>
              <td>{point.rain == null ? 'Unknown' : `${point.rain.toFixed(2)} in/hr`}</td>
              <td>{point.snow == null ? 'Unknown' : `${point.snow.toFixed(2)} in/hr`}</td>
              <td><RiskBadge risk={point.risk} /></td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </details>
  )
}

export default function App() {
  const [form, setForm] = useState(initialForm)
  const [trip, setTrip] = useState(null)
  const [activeId, setActiveId] = useState(null)
  const [pointId, setPointId] = useState(null)
  const [heat, setHeat] = useState(true)
  const [hour, setHour] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const pending = useRef(null)

  const selectRoute = useCallback(id => { setActiveId(id); setPointId(null) }, [])
  const selectPoint = useCallback((id, point) => { setActiveId(id); setPointId(point) }, [])
  const activeRoute = trip?.routes.find(route => route.id === activeId)
  const selectedPoint = activeRoute?.checkpoints[pointId]

  const requestTrip = useCallback(async (inputs, demo = false) => {
    pending.current?.abort()
    const controller = new AbortController()
    pending.current = controller
    setLoading(true)
    setError('')
    try {
      const submit = browser_weather => fetch('/api/trips/', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: controller.signal,
        body: JSON.stringify({
          ...inputs, browser_weather, mode: demo ? 'demo' : 'live', load: Number(inputs.load),
          departure: demo ? undefined : new Date(inputs.departure).toISOString(),
        }),
      })
      const response = await submit()
      let data = await response.json()
      if (!response.ok) throw new Error(data.error || 'The trip could not be analyzed.')
      if (data.forecast_retry) {
        try {
          const readings = await recoverWeather(data.forecast_retry, controller.signal)
          const retry = await submit(readings)
          if (retry.ok) data = await retry.json()
        } catch {
          // Keep the original routes available for inspection if both requests fail.
        }
        if (controller.signal.aborted) return
        if (data.forecast_retry) setError('Live weather is unavailable. Retry Analyze trip in a few minutes.')
      }
      if (pending.current !== controller) return
      setTrip(data)
      selectRoute(data.recommended ?? data.routes[0].id)
      setHour(0)
      setPlaying(false)
      setHeat(true)
      if (demo) setForm({ ...inputs, departure: localInput(new Date(data.departure)) })
    } catch (problem) {
      if (pending.current !== controller || controller.signal.aborted) return
      const message = problem instanceof SyntaxError || problem instanceof TypeError
        ? 'Could not reach the trip service. Please try again.' : problem.message
      setError(message)
    } finally {
      if (pending.current === controller && !controller.signal.aborted) setLoading(false)
    }
  }, [selectRoute])

  useEffect(() => {
    requestTrip(initialForm(), true)
    return () => pending.current?.abort()
  }, [requestTrip])

  useEffect(() => {
    if (!playing || !trip) return
    if (hour >= trip.forecast_hours) { setPlaying(false); return }
    const timer = window.setTimeout(() => setHour(hour + 1), 280)
    return () => window.clearTimeout(timer)
  }, [playing, hour, trip])

  return (
    <>
      <header className="topbar">
        <div className="top-inner">
          <a className="brand" href="/" aria-label="Roadwise home"><span><Truck size={22} strokeWidth={2.2} /></span>roadwise<span className="brand-period">.</span></a>
          <div className="top-label"><Compass size={16} /> Truck route planner</div>
        </div>
      </header>
      <main className="page">
        <div className="page-intro">
          <div><h1>Plan a safer trip.</h1><p>Compare truck routes by weather risk, cargo weight, and travel time.</p></div>
          {trip && <span className={`mode-tag ${trip.mode}`}><i /> {trip.mode === 'demo' ? 'Example trip · simulated weather' : 'Live routing & forecast'}</span>}
        </div>
        {error && <div className="error-banner" role="alert">{error}{trip && ' The previous trip is still shown.'}</div>}
        <div className="workspace">
          <div className="sidebar">
            <TripForm form={form} setForm={setForm} loading={loading}
              onAnalyze={event => { event.preventDefault(); requestTrip(form) }}
              onExample={() => requestTrip({
                ...initialForm(), spacing: form.spacing,
                load: form.load !== '' && Number(form.load) >= 0 && Number(form.load) <= 250_000 ? form.load : SAMPLE.load,
              }, true)} />
            <RouteOptions trip={trip} activeId={activeId} onSelect={selectRoute} />
          </div>
          <div className="visual-column">
            <section className="panel map-panel" aria-label="Trip visualization">
              <div className="map-heading">
                <div><h2>Trip map</h2>
                  <p>{trip ? <>{trip.origin.name.split(',')[0]} <MoveRight size={14} /> {trip.destination.name.split(',')[0]}</>
                    : 'Route geometry and weather checkpoints'}</p></div>
                {trip && <span className="map-count"><MapPin size={14} /> {trip.routes.reduce((sum, route) => sum + route.checkpoints.length, 0)} checkpoints</span>}
              </div>
              <div className="map-surface">
                <TripMap trip={trip} activeId={activeId} selectedPoint={selectedPoint} heat={heat} hour={hour}
                  onSelectPoint={selectPoint} onSelectRoute={selectRoute} />
                {trip && <div className="map-legend" aria-label="Map risk legend">
                  <strong>Risk at ETA</strong>
                  {[0, 1, 2, 3, 4, null].map(risk => <span key={risk ?? 'unknown'}><i style={{ background: riskColor(risk) }} />{riskLabel(risk)}</span>)}
                </div>}
                {selectedPoint && <CheckpointDetails point={selectedPoint} onClose={() => setPointId(null)} />}
                {loading && !trip && <div className="map-loading" role="status"><span className="spinner" /> Loading example trip…</div>}
              </div>
              {trip && <Forecast trip={trip} enabled={heat} setEnabled={setHeat} hour={hour} setHour={setHour}
                playing={playing} setPlaying={setPlaying} />}
            </section>
            <CheckpointList route={activeRoute} selectedId={pointId} onSelect={selectPoint} />
          </div>
        </div>
        <footer>
          <p><ShieldCheck size={16} /> Weather guidance only. Check closures and vehicle restrictions before departure.</p>
          <p>Routing by <a href="https://valhalla.github.io/valhalla/">Valhalla</a> · Forecasts by <a href="https://open-meteo.com/">Open-Meteo</a></p>
        </footer>
      </main>
    </>
  )
}
