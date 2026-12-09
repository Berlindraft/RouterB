import { useEffect, useRef } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'

const center = [38.5, -98.5]
const zoom = 4
const tilesUrl = import.meta.env.VITE_MAP_TILES_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
const attribution = import.meta.env.VITE_MAP_TILES_ATTRIBUTION ||
  '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'

function stopPopup(stop) {
  const root = document.createElement('div')
  const title = document.createElement('strong')
  title.textContent = stop.name
  const details = document.createElement('p')
  details.textContent = [stop.address, stop.city + ', ' + stop.state].filter(Boolean).join(' · ')
  const price = document.createElement('p')
  price.textContent = stop.gallons_purchased.toFixed(2) + ' gal · $' + stop.cost_usd.toFixed(2)
  root.append(title, details, price)
  return root
}

export default function RouteMap({ plan, selected, onSelect, showStops }) {
  const element = useRef(null)
  const map = useRef(null)
  const route = useRef(null)
  const stations = useRef(null)
  const markers = useRef(new Map())

  useEffect(() => {
    const view = L.map(element.current, { scrollWheelZoom: false, zoomControl: false }).setView(center, zoom)
    L.control.zoom({ position: 'bottomleft' }).addTo(view)
    L.tileLayer(tilesUrl, { maxZoom: 19, attribution }).addTo(view)
    map.current = view
    route.current = L.featureGroup().addTo(view)
    stations.current = L.layerGroup()
    const observer = new ResizeObserver(() => view.invalidateSize())
    observer.observe(element.current)
    return () => {
      observer.disconnect()
      view.remove()
    }
  }, [])

  useEffect(() => {
    const view = map.current
    route.current.clearLayers()
    stations.current.clearLayers()
    markers.current.clear()
    if (!plan) {
      view.setView(center, zoom, { animate: false })
      return
    }

    const road = L.geoJSON(plan.map, {
      filter: feature => feature.geometry.type === 'LineString',
      style: { color: '#0b6250', weight: 5, opacity: 0.95 },
    }).addTo(route.current)
    for (const feature of plan.map.features) {
      const { kind, label, number } = feature.properties
      if (kind === 'route') continue
      const point = L.GeoJSON.coordsToLatLng(feature.geometry.coordinates)
      if (kind === 'fuel_stop') {
        const marker = L.marker(point, {
          title: 'Fuel stop ' + number + ': ' + feature.properties.name,
          alt: 'Fuel stop ' + number + ': ' + feature.properties.name,
          icon: L.divIcon({ className: 'station-pin', html: String(number), iconSize: [36, 36] }),
        }).bindPopup(stopPopup(feature.properties)).on('click', () => onSelect(number)).addTo(stations.current)
        markers.current.set(number, marker)
      } else {
        const tip = document.createElement('span')
        tip.textContent = (kind === 'start' ? 'Departure: ' : 'Destination: ') + label
        L.circleMarker(point, { radius: 7, color: '#f9f6ed', weight: 2,
          fillColor: kind === 'start' ? '#146653' : '#b94827', fillOpacity: 1 })
          .bindTooltip(tip).addTo(route.current)
      }
    }
    const bounds = road.getBounds()
    if (bounds.isValid()) view.fitBounds(bounds, { padding: [45, 45], maxZoom: 13, animate: false })
  }, [plan, onSelect])

  useEffect(() => {
    const view = map.current
    if (showStops) {
      stations.current.addTo(view)
      const marker = markers.current.get(selected)
      if (marker) marker.openPopup()
    } else {
      view.removeLayer(stations.current)
    }
  }, [selected, showStops, plan])

  return <div className="route-map" ref={element} role="region" aria-label="Interactive route map with zoom controls" />
}
