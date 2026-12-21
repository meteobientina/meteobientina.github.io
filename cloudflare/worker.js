/**
 * MeteoBientina Cloudflare Worker
 * Schedule: every 5 minutes. Store 30 days of observations in Workers KV, compressing older samples to hourly snapshots.
 * Bind namespace as WEATHER_KV; set WU_API_KEY as an encrypted Secret.
 * No keys/tokens in public files.
 */

const STATION = "IBIENT6";
const STORE_KEY = "station:IBIENT6:rolling";
const HISTORY_MS = 30 * 24 * 60 * 60 * 1000;
const HIGH_RES_MS = 48 * 60 * 60 * 1000;
const FIELDS = ["temp", "humidity", "pressure", "wind", "gust", "rain", "rainrate", "solar", "uv"];
const ALLOWED_ORIGINS = new Set(["https://meteobientina.github.io", "https://iz5rkl.github.io"]);

function numberOrNull(value) {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function fromWU(row) {
  const m = row.metric || {};
  const time = row.obsTimeUtc;
  if (!time || !Number.isFinite(Date.parse(time))) throw new Error("Missing observation timestamp");
  return {
    time,
    temp: numberOrNull(m.temp),
    humidity: numberOrNull(row.humidity),
    pressure: numberOrNull(m.pressure),
    wind: numberOrNull(m.windSpeed),
    gust: numberOrNull(m.windGust),
    winddir: numberOrNull(row.winddir),
    rain: numberOrNull(m.precipTotal),
    rainrate: numberOrNull(m.precipRate),
    dew: numberOrNull(m.dewpt),
    qc: numberOrNull(row.qcStatus),
    solar: numberOrNull(row.solarRadiation),
    uv: numberOrNull(row.uv)
  };
}

async function weatherRequest(apiKey, path) {
  const u = new URL("https://api.weather.com/v2/pws/" + path);
  u.search = new URLSearchParams({
    stationId: STATION,
    format: "json",
    units: "m",
    numericPrecision: "decimal",
    apiKey
  }).toString();
  const response = await fetch(u, { headers: { Accept: "application/json" }, signal: AbortSignal.timeout(20000) });
  if (!response.ok) throw new Error("Weather API HTTP " + response.status);
  const json = await response.json();
  if (!Array.isArray(json.observations)) throw new Error("Weather API invalid response");
  return json.observations;
}

async function refresh(env) {
  if (!env.WU_API_KEY || !env.WEATHER_KV) throw new Error("Missing WU_API_KEY or WEATHER_KV binding");
  const rows = await weatherRequest(env.WU_API_KEY, "observations/current");
  if (!rows.length) throw new Error("Weather API returned no observations");
  const current = fromWU(rows[0]);
  const age = Date.now() - Date.parse(current.time);
  if (age > 30 * 60 * 1000 || age < -5 * 60 * 1000) throw new Error("Weather observation not recent");

  const previous = (await env.WEATHER_KV.get(STORE_KEY, "json")) || {};
  // Never replace a newer measurement with an older one.
  if (previous.current?.time && Date.parse(previous.current.time) > Date.parse(current.time)) {
    throw new Error("Weather API returned an older observation");
  }
  const cutoff = Date.now() - HISTORY_MS;
  const byTime = new Map();
  for (const point of Array.isArray(previous.history) ? previous.history : []) {
    if (!point?.time || !Number.isFinite(Date.parse(point.time)) || Date.parse(point.time) < cutoff) continue;
    byTime.set(point.time, { time: point.time, ...Object.fromEntries(FIELDS.map(k => [k, numberOrNull(point[k])])) });
  }
  const fields = Object.fromEntries(FIELDS.map(k => [k, current[k]]));
  byTime.set(current.time, { time: current.time, ...fields });

  // One initial import of Weather Underground's historical endpoint if available.
  // Subsequent samples are accumulated by the 5-minute scheduler.
  if (byTime.size < 3) {
    try {
      const history = await weatherRequest(env.WU_API_KEY, "observations/all/1day");
      for (const item of history) {
        const sample = fromWU(item);
        if (Date.parse(sample.time) < cutoff) continue;
        const old = byTime.get(sample.time) || {};
        byTime.set(sample.time, {
          time: sample.time,
          ...Object.fromEntries(FIELDS.map(k => [k, old[k] ?? sample[k] ?? null]))
        });
      }
    } catch (e) {
      // The historical endpoint is optional; do not interrupt live collection.
      console.log("Historical import unavailable:", e instanceof Error ? e.message : "unknown");
    }
  }
  byTime.set(current.time, { time: current.time, ...fields });
  // Un campione ogni 5 minuti per le ultime 48 ore; poi circa uno/ora.
  // Evita una risposta troppo grande dopo settimane di funzionamento.
  const sortedPoints=Array.from(byTime.values()).sort((a,b)=>Date.parse(a.time)-Date.parse(b.time));
  const hourly=new Map(),detailed=[];
  for(const sample of sortedPoints){
    const ts=Date.parse(sample.time);
    if(ts>=Date.now()-HIGH_RES_MS){
      detailed.push(sample);
    }else{
      const hour=Math.floor(ts/3600000);
      // Conserva l'ultima misura osservata nell'ora.
      hourly.set(hour,sample);
    }
  }
  const compactHistory=[...hourly.values(),...detailed].sort((a,b)=>Date.parse(a.time)-Date.parse(b.time));
  const result = {
    station: STATION,
    current,
    history: compactHistory,
    collected_at: new Date().toISOString(),
    source: "Weather Underground via Cloudflare Workers"
  };
  if (previous.current?.time === current.time) {
    // Don't waste a KV write if the measurement has not changed.
    console.log("No new observation:", current.time);
    return;
  }
  await env.WEATHER_KV.put(STORE_KEY, JSON.stringify(result));
  console.log("Stored fresh observation:", current.time, "history samples:", result.history.length);
}

function cors(request) {
  const origin = request.headers.get("Origin");
  return {
    ...(ALLOWED_ORIGINS.has(origin) ? { "Access-Control-Allow-Origin": origin } : {}),
    "Access-Control-Allow-Methods": "GET, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Vary": "Origin"
  };
}

export default {
  async scheduled(_event, env, ctx) {
    ctx.waitUntil(refresh(env));
  },
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: cors(request) });
    }
    if (request.method !== "GET") return new Response("Method not allowed", { status: 405 });
    if (url.pathname !== "/data") {
      return new Response("MeteoBientina data API. Open /data", { status: 200, headers: { "Content-Type": "text/plain; charset=utf-8" } });
    }
    if (!env.WEATHER_KV) return new Response(JSON.stringify({ error: "KV not configured" }), { status: 503, headers: { ...cors(request), "Content-Type": "application/json" } });
    const data = await env.WEATHER_KV.get(STORE_KEY);
    if (!data) return new Response(JSON.stringify({ error: "No weather observations yet" }), { status: 503, headers: { ...cors(request), "Content-Type": "application/json" } });
    return new Response(data, { headers: { ...cors(request), "Content-Type": "application/json; charset=utf-8", "Cache-Control": "public, max-age=60" } });
  }
};
