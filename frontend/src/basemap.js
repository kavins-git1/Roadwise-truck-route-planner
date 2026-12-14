import L from 'leaflet'
import { feature, mesh } from 'topojson-client'
import countries from 'world-atlas/countries-110m.json'
import states from 'us-atlas/states-10m.json'
import { maplibreGL } from '@maplibre/maplibre-gl-leaflet'
import { setWorkerUrl } from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import 'maplibre-gl/dist/maplibre-gl.css'

const style = import.meta.env.VITE_MAP_STYLE || 'https://tiles.openfreemap.org/styles/positron'
const overviewCredit = 'Natural Earth &amp; U.S. Census'
const streetCredit = '<a href="https://openfreemap.org/">OpenFreeMap</a> &middot; &copy; <a href="https://openmaptiles.org/">OpenMapTiles</a> &middot; &copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'

setWorkerUrl(workerUrl)

export function addBasemap(map) {
  const host = map.getContainer()
  const overview = map.createPane('overview')
  overview.style.zIndex = 180
  overview.style.pointerEvents = 'none'
  const renderer = L.canvas({ pane: 'overview', padding: .1 })
  L.geoJSON(feature(countries, countries.objects.countries), {
    renderer, interactive: false, color: '#aabeb6', weight: .85,
    fillColor: '#f3f7f3', fillOpacity: 1,
  }).addTo(map)
  L.geoJSON(mesh(states, states.objects.states, (first, second) => first !== second), {
    renderer, interactive: false, color: '#bacbc3', weight: 1, dashArray: '4 3',
  }).addTo(map)
  map.attributionControl.addAttribution(overviewCredit)
  host.dataset.basemap = 'overview'

  const layer = maplibreGL({ style, attributionControl: false })
  try {
    layer.addTo(map)
    const streets = layer.getMaplibreMap()
    streets.on('idle', () => {
      if (host.dataset.basemap === 'streets' || !streets.queryRenderedFeatures().length) return
      map.attributionControl.removeAttribution(overviewCredit)
      map.attributionControl.addAttribution(streetCredit)
      host.dataset.basemap = 'streets'
    })
    streets.on('webglcontextlost', () => {
      if (host.dataset.basemap !== 'streets') return
      map.attributionControl.removeAttribution(streetCredit)
      map.attributionControl.addAttribution(overviewCredit)
      host.dataset.basemap = 'overview'
    })
  } catch {
    // The 2D geographic overview also works when WebGL is unavailable.
    if (map.hasLayer(layer)) map.removeLayer(layer)
  }
}
