// Exact independent Earth-in pilot bounds. Never infer the pilot from a Google place name.
export const PUBLIC_PILOT_BBOX=Object.freeze([87.46168,25.75880,87.48142,25.77666]);
export const PILOT_CENTER=Object.freeze({lat:25.76773,lng:87.47155});

export function validPoint(p) {
  return Boolean(p&&Number.isFinite(p.lat)&&Number.isFinite(p.lng)&&p.lat>=-80&&p.lat<=84&&p.lng>=-180&&p.lng<=180);
}
export function rectangleBounds(first,second) {
  if(!validPoint(first)||!validPoint(second))return null;
  const west=Math.min(first.lng,second.lng),east=Math.max(first.lng,second.lng);
  const south=Math.min(first.lat,second.lat),north=Math.max(first.lat,second.lat);
  if(east-west<.00001||north-south<.00001||east-west>.25||north-south>.25)return null;
  return {west,south,east,north};
}
// Only retain independent, non-Google sample areas in durable browser storage.
// Google place context and map selections stay in this running tab, never the agent.
export function persistedAreas(places,samplePlaces) {
  const safe=a=>a&&a.mapSource!=='google'&&!a.geoBounds&&!a.center;
  return {area:safe(places.area)?places.area:samplePlaces[0],saved:places.saved.filter(safe)};
}
