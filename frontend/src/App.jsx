import { useEffect, useRef, useState } from 'react'
import RouteMap from './RouteMap.jsx'

const examples = [
  ['Dallas, TX', 'Denver, CO', 'Dallas → Denver'],
  ['Chicago, IL', 'Denver, CO', 'Chicago → Denver'],
  ['Dallas, TX', 'Oklahoma City, OK', 'Dallas → Oklahoma City'],
]
const initialTrip = { start: examples[0][0], finish: examples[0][1], initial_fuel_gallons: 50 }
const money = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })
const number = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 })
const fuelQuantity = new Intl.NumberFormat('en-US', { maximumFractionDigits: 4 })
const fuelPrice = new Intl.NumberFormat('en-US', {
  style: 'currency', currency: 'USD', minimumFractionDigits: 3, maximumFractionDigits: 6,
})
const accuracy = { city_centroid: 'City estimate', address_geocode: 'Address geocoded', station: 'Station coordinates' }

function App() {
  const [trip, setTrip] = useState(initialTrip)
  const [plan, setPlan] = useState(null)
  const [selected, setSelected] = useState(null)
  const [showStops, setShowStops] = useState(true)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [lastRequest, setLastRequest] = useState(initialTrip)
  const request = useRef(null)

  useEffect(() => () => request.current?.abort(), [])

  async function planTrip(event) {
    event.preventDefault()
    if (pending) return
    const body = { ...trip, start: trip.start.trim(), finish: trip.finish.trim() }
    if (!body.start || !body.finish) {
      setError('Enter a departure and destination.')
      return
    }
    const controller = new AbortController()
    request.current = controller
    setPending(true)
    setPlan(null)
    setSelected(null)
    setShowStops(true)
    setError('')
    setLastRequest(body)
    try {
      const response = await fetch('/api/routes/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
        signal: controller.signal,
      })
      const result = await response.json().catch(() => null)
      if (!response.ok || !result?.map) {
        throw new Error(result?.error?.message ?? 'Confirm the Django server is running and try again.')
      }
      setPlan(result)
    } catch (failure) {
      if (!controller.signal.aborted) setError(failure.message === 'Failed to fetch'
        ? 'The route service could not be reached. Check your connection and try again.'
        : failure.message)
    } finally {
      if (!controller.signal.aborted) setPending(false)
    }
  }

  function updateTrip({ target: { name, value } }) {
    setTrip(current => ({ ...current, [name]: name === 'initial_fuel_gallons' && value !== '' ? Number(value) : value }))
  }

  const fuel = plan?.fuel
  const count = fuel?.stops.length ?? 0

  return (
    <>
      <header className="topbar">
        <div className="shell header-inner">
          <a href="/" className="wordmark"><span className="brand-symbol" aria-hidden="true" />RouterB</a>
          <span className="header-detail">U.S. fuel route planner</span>
          <a className="api-link" href="#api-request">API request <span aria-hidden="true">↘</span></a>
        </div>
      </header>
      <main className="shell">
        <div className="intro">
          <h1>Plan your fuel stops.</h1>
          <p>Choose a route and see where to refuel, how much to buy, and what you’ll spend along the way.</p>
        </div>
        <div className="workspace">
          <aside className="journey" aria-labelledby="journey-title">
            <h2 id="journey-title">Trip details</h2>
            <form onSubmit={planTrip} aria-busy={pending}>
              <div className="location-fields">
                <div className="endpoints" aria-hidden="true"><i /><i /></div>
                <div>
                  <label htmlFor="start">Departure</label>
                  <input id="start" name="start" value={trip.start} onChange={updateTrip} required maxLength={160} />
                  <label htmlFor="finish">Destination</label>
                  <input id="finish" name="finish" value={trip.finish} onChange={updateTrip} required maxLength={160} />
                </div>
                <button className="swap" type="button" aria-label="Swap departure and destination" onClick={() =>
                  setTrip(current => ({ ...current, start: current.finish, finish: current.start }))}>⇅</button>
              </div>
              <p className="field-hint">Use a U.S. city and state code or a full street address.</p>
              <div className="fuel-input">
                <label htmlFor="initial-fuel">Starting fuel</label>
                <div><input id="initial-fuel" name="initial_fuel_gallons" type="number" min="0" max="50" step="any" value={trip.initial_fuel_gallons} onChange={updateTrip} required /><span>gal</span></div>
              </div>
              <button className="primary" type="submit" disabled={pending}>{pending ? 'Planning route…' : 'Plan route'} <span aria-hidden="true">→</span></button>
              {error && <p className="error" role="alert">{error}</p>}
            </form>
            <div className="examples">
              <h3>Try an example</h3>
              {examples.map(([start, finish, label]) => (
                <button key={label} type="button" onClick={() => setTrip({ ...initialTrip, start, finish })}>
                  {label}<span aria-hidden="true">↗</span>
                </button>
              ))}
            </div>
            <p className="vehicle"><span>500 mi</span> max range <i aria-hidden="true" /> <span>10 mpg</span> efficiency</p>
          </aside>
          <section className="results" aria-label="Route and fuel results">
            <div className="map-heading">
              <div><h2>{plan ? 'Route overview' : 'Route map'}</h2><p>{plan ? plan.start.label + ' → ' + plan.finish.label : 'Fuel stops will appear along your route.'}</p></div>
              {plan && <a className="export-link" href={plan.map_url} target="_blank" rel="noreferrer">Open SVG <span aria-hidden="true">↗</span></a>}
            </div>
            <div className="map-frame">
              <RouteMap plan={plan} selected={selected} onSelect={setSelected} showStops={showStops} />
              {pending && <div className="map-pending" role="status"><i /><i /><span>Finding the road route and fuel stops…</span></div>}
              {count > 0 && <label className="map-toggle"><input type="checkbox" checked={showStops} onChange={event => setShowStops(event.target.checked)} /> Fuel stops</label>}
            </div>
            {plan && (
              <>
                <dl className="metrics" aria-label="Trip summary" aria-live="polite">
                  <div><dt>Fuel cost en route</dt><dd>{money.format(fuel.total_cost_usd)}</dd></div>
                  <div><dt>Distance</dt><dd>{number.format(plan.distance_miles)} <small>mi</small></dd></div>
                  <div><dt>Fuel purchased</dt><dd>{number.format(fuel.purchased_gallons)} <small>gal</small></dd></div>
                  <div><dt>Stops</dt><dd>{count}</dd></div>
                </dl>
                <div className="fuel-plan">
                  <h2>Fuel plan</h2>
                  {count === 0 ? <p>You can reach the destination on the fuel you started with.</p> :
                    <ol>
                      {fuel.stops.map((stop, index) => (
                        <li key={stop.station_id}>
                          <button type="button" className="stop-row" aria-pressed={selected === index + 1}
                            onClick={() => { setShowStops(true); setSelected(index + 1) }}>
                            <span className="stop-number">{index + 1}</span>
                            <span className="stop-name"><strong>{stop.name}</strong>
                              <small>{stop.city}, {stop.state} · Mile {number.format(stop.mile_from_start)} · {accuracy[stop.location_accuracy]}</small></span>
                            <span className="stop-purchase"><strong>{money.format(stop.cost_usd)}</strong><small>{fuelQuantity.format(stop.gallons_purchased)} gal × {fuelPrice.format(stop.price_per_gallon_usd)}/gal</small></span>
                          </button>
                        </li>
                      ))}
                    </ol>
                  }
                  <p className="assumptions">Prices come from the supplied CSV. Cost covers fuel bought during the trip. Mileage excludes station detours.</p>
                </div>
              </>
            )}
          </section>
        </div>
        <details className="api-details" id="api-request">
          <summary>API request <code>POST /api/routes/</code></summary>
          <p>Send this JSON to the Django server at <code>http://127.0.0.1:8010</code>.</p>
          <pre>{JSON.stringify(lastRequest, null, 2)}</pre>
        </details>
      </main>
    </>
  )
}

export default App
