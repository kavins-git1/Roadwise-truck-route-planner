# Roadwise walkthrough

Target length **6–7 minutes**. Use a 1440×900 browser viewport if available. Start with the app open and the three example routes loaded.

| Time | On screen | Talk track |
| --- | --- | --- |
| 0:00–0:40 | The trip form and map | “This is Roadwise. I enter a trip and get a weather comparison tailored to the departure time and cargo load. The first screen is a labeled Denver-to-Albuquerque example so we can walk through three predictable routes.” |
| 0:40–1:30 | Origin, destination, departure, weight, and checkpoint intervals | Explain that the form accepts cities or coordinates and displays the browser time zone. Show the 10, 25, and 50 mile options. Point out the distinction between cargo weight and gross vehicle weight. |
| 1:30–2:30 | Route options and map selection | Compare the No Travel miles on I-25 with the US-285 option. Select US-160 and identify its severe miles. Explain the ranking in order. Click a colored checkpoint and read its ETA, wind, rain, snow, and risk reason. |
| 2:30–3:30 | Forecast heat layer and checkpoint table | Move the slider from Now to +12 and +24, then start and pause playback. Explain snapshot-time heat versus ETA-based checkpoint color. Toggle the heat layer off and open the selected route's checkpoint table. |
| 3:30–4:30 | A live trip | Analyze two cities or coordinates. Confirm the resolved endpoints. If the provider returns fewer than three routes, explain the count shown. Point out that the example dataset is flagged separately from live results. |
| 4:30–5:40 | Repository and tests | Open `server/risk.py`, `server/trips.py`, and the backend tests. Show the exact wind/load boundaries, the distance-weighted mile estimates, and the exclusion of incomplete forecasts. Mention that Vite builds React and Django serves the build and JSON API together. |
| 5:40–6:20 | Deployment and closing view | Show the hosted URL and README. Return to the map and summarize what the driver can compare. Mention that vehicle-specific restrictions and current closures still need to be checked. |
