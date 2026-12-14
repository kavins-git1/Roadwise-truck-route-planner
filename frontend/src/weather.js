// Retry from the browser when the hosting network cannot reach Open-Meteo.
export async function recoverWeather(retry, signal) {
  const records = []
  for (let offset = 0; offset < retry.locations.length; offset += 40) {
    const points = retry.locations.slice(offset, offset + 40)
    const params = new URLSearchParams({
      latitude: points.map(point => point[0]).join(','),
      longitude: points.map(point => point[1]).join(','),
      hourly: 'wind_speed_10m,rain,showers,snowfall',
      wind_speed_unit: 'mph', timezone: 'GMT', timeformat: 'unixtime',
      start_date: retry.start, end_date: retry.end,
    })
    const response = await fetch('https://api.open-meteo.com/v1/forecast?' + params, {
      signal: AbortSignal.any([signal, AbortSignal.timeout(15000)]),
    })
    if (!response.ok) throw new Error('Forecast provider unavailable')
    const data = await response.json()
    const results = Array.isArray(data) ? data : [data]
    if (results.length !== points.length) throw new Error('Incomplete location response')
    results.forEach(({ hourly }, index) => {
      const rows = hourly.time.map((_, i) => [
        hourly.wind_speed_10m[i], hourly.rain[i], hourly.showers[i], hourly.snowfall[i],
      ])
      records.push([...points[index], hourly.time[0], rows])
    })
  }
  return records
}
