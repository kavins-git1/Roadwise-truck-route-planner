import { useEffect, useRef } from 'react'
import L from 'leaflet'
import { LocateFixed, Minus, Plus } from 'lucide-react'
import { riskColor, ROUTE_COLORS, RISK_COLORS } from './format.js'

const DEFAULT_CENTER = [37.4, -105.5]

function fitTrip(map, trip) {
  if (!map || !trip) return
  const bounds = L.latLngBounds(trip.routes.flatMap(route => route.coordinates))
  map.fitBounds(bounds, { paddingTopLeft: [36, 37], paddingBottomRight: [46, 55], maxZoom: 11 })
}

function endpoint(group, place, text) {
  const marker = document.createElement('span')
  marker.className = 'endpoint-marker'
  marker.textContent = text
  L.marker([place.lat, place.lon], {
    icon: L.divIcon({ html: marker, className: 'endpoint-icon', iconSize: [30, 30], iconAnchor: [15, 15] }),
    keyboard: false,
  }).addTo(group)
  const label = document.createElement('span')
  label.textContent = place.name.split(',')[0]
  L.tooltip({ permanent: true, direction: 'right', offset: [20, 0], className: 'endpoint-label' })
    .setLatLng([place.lat, place.lon]).setContent(label).addTo(group)
}

function heatCanvas(radius, color) {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = radius * 2
  const ctx = canvas.getContext('2d')
  const gradient = ctx.createRadialGradient(radius, radius, 0, radius, radius, radius)
  gradient.addColorStop(0, `${color}a8`)
  gradient.addColorStop(.42, `${color}64`)
  gradient.addColorStop(1, `${color}00`)
  ctx.fillStyle = gradient
  ctx.fillRect(0, 0, canvas.width, canvas.height)
  return canvas
}

function drawHeat(map, canvas, trip, hour, spritesByRadius) {
  const size = map.getSize()
  const ratio = Math.min(window.devicePixelRatio || 1, 2)
  if (canvas.width !== Math.round(size.x * ratio) || canvas.height !== Math.round(size.y * ratio)) {
    canvas.width = Math.round(size.x * ratio)
    canvas.height = Math.round(size.y * ratio)
    canvas.style.width = `${size.x}px`
    canvas.style.height = `${size.y}px`
  }
  L.DomUtil.setPosition(canvas, map.containerPointToLayerPoint([0, 0]))
  const ctx = canvas.getContext('2d')
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0)
  ctx.clearRect(0, 0, size.x, size.y)
  if (!trip) return

  const radius = Math.round(Math.min(58, Math.max(28, 26 + (map.getZoom() - 5) * 8)))
  if (!spritesByRadius.has(radius)) {
    spritesByRadius.set(radius, RISK_COLORS.map(color => heatCanvas(radius, color)))
  }
  const sprites = spritesByRadius.get(radius)
  const cells = new Map()
  const grid = Math.max(10, radius / 2)
  for (const route of trip.routes) {
    for (const checkpoint of route.checkpoints) {
      const risk = checkpoint.forecast[hour]
      if (risk == null) continue
      const { x, y } = map.latLngToContainerPoint(checkpoint.position)
      if (x < -radius || y < -radius || x > size.x + radius || y > size.y + radius) continue
      const key = `${Math.floor(x / grid)}:${Math.floor(y / grid)}`
      const previous = cells.get(key)
      if (!previous || previous.risk < risk) cells.set(key, { x, y, risk })
    }
  }
  for (const { x, y, risk } of [...cells.values()].sort((a, b) => a.risk - b.risk)) {
    ctx.globalAlpha = risk === 0 ? .62 : .95
    ctx.drawImage(sprites[risk], x - radius, y - radius)
  }
}

export default function TripMap({ trip, activeId, selectedPoint, heat, hour, onSelectPoint, onSelectRoute }) {
  const container = useRef(null)
  const mapRef = useRef(null)
  const routesRef = useRef(null)
  const highlightRef = useRef(null)
  const heatRef = useRef(null)
  const rendererRef = useRef(null)
  const drawRef = useRef(null)
  const spritesRef = useRef(new Map())

  useEffect(() => {
    const map = L.map(container.current, { zoomControl: false, scrollWheelZoom: false, minZoom: 2, zoomSnap: .25 })
      .setView(DEFAULT_CENTER, 6)
    map.attributionControl.setPrefix(false)
    let disposed = false
    import('./basemap.js').then(({ addBasemap }) => {
      if (!disposed) addBasemap(map)
    }).catch(error => console.error('Could not initialize the basemap.', error))
    const heatPane = map.createPane('forecast-heat')
    heatPane.style.zIndex = 360
    heatPane.style.pointerEvents = 'none'
    const canvas = L.DomUtil.create('canvas', 'weather-canvas', heatPane)
    canvas.setAttribute('aria-hidden', 'true')
    heatRef.current = canvas
    rendererRef.current = L.canvas({ padding: .25 }).addTo(map)
    routesRef.current = L.layerGroup().addTo(map)
    highlightRef.current = L.layerGroup().addTo(map)
    mapRef.current = map
    const resize = new ResizeObserver(() => map.invalidateSize({ pan: false }))
    resize.observe(container.current)
    let frame
    const schedule = () => {
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(() => drawRef.current?.())
    }
    map.on('move zoom resize', schedule)
    return () => {
      disposed = true
      cancelAnimationFrame(frame)
      resize.disconnect()
      map.remove()
      mapRef.current = null
    }
  }, [])

  useEffect(() => { fitTrip(mapRef.current, trip) }, [trip])

  useEffect(() => {
    const group = routesRef.current
    group.clearLayers()
    if (!trip) return
    const ordered = [...trip.routes].sort((a, b) => Number(a.id === activeId) - Number(b.id === activeId))
    for (const route of ordered) {
      const active = route.id === activeId
      const style = { renderer: rendererRef.current }
      L.polyline(route.coordinates, { ...style, color: '#fff', weight: active ? 8 : 5, interactive: false }).addTo(group)
      L.polyline(route.coordinates, {
        ...style, color: ROUTE_COLORS[Number(route.id) - 1], weight: active ? 5 : 3,
        opacity: active ? 1 : .8,
      }).on('click', () => onSelectRoute(route.id)).addTo(group)
      for (const point of route.checkpoints) {
        L.circleMarker(point.position, {
          ...style, radius: active ? 5 : 3.6, fillColor: riskColor(point.risk),
          fillOpacity: active ? 1 : .92, color: '#fff', weight: 1.4,
        }).on('click', () => onSelectPoint(route.id, point.id)).addTo(group)
      }
    }
    endpoint(group, trip.origin, 'A')
    endpoint(group, trip.destination, 'B')
  }, [trip, activeId, onSelectPoint, onSelectRoute])

  useEffect(() => {
    highlightRef.current.clearLayers()
    if (selectedPoint) {
      const route = trip.routes.find(item => item.id === activeId)
      L.polyline(route.segments[selectedPoint.id], {
        renderer: rendererRef.current, color: riskColor(selectedPoint.risk),
        weight: 7, opacity: .85, interactive: false,
      }).addTo(highlightRef.current)
      L.circleMarker(selectedPoint.position, {
        renderer: rendererRef.current, radius: 8, color: '#fff', weight: 2.4,
        fillColor: riskColor(selectedPoint.risk), fillOpacity: 1, interactive: false,
      }).addTo(highlightRef.current)
    }
  }, [trip, activeId, selectedPoint])

  useEffect(() => {
    drawRef.current = () => drawHeat(mapRef.current, heatRef.current, heat ? trip : null, hour, spritesRef.current)
    const frame = requestAnimationFrame(() => drawRef.current?.())
    return () => cancelAnimationFrame(frame)
  }, [trip, heat, hour])

  return (
    <>
      <div ref={container} className="leaflet-map" aria-label="Map of route options and forecast checkpoints" />
      <div className="map-controls">
        <div>
          <button type="button" aria-label="Zoom in" title="Zoom in" onClick={() => mapRef.current.zoomIn()}><Plus size={18} /></button>
          <button type="button" aria-label="Zoom out" title="Zoom out" onClick={() => mapRef.current.zoomOut()}><Minus size={18} /></button>
        </div>
        <button type="button" aria-label="Fit all routes" title="Fit all routes" onClick={() => fitTrip(mapRef.current, trip)}><LocateFixed size={17} /></button>
      </div>
    </>
  )
}
