import saved from "./saved.js";
export const samplePlaces = [
 {city:'Purnea',region:'Bihar',field:'',temp:27,weather:'Partly cloudy',rain:20,wind:12,humidity:68,points:[]},
 {city:'Bekwai',region:'Ghana',field:'',temp:29,weather:'Cloudy',rain:45,wind:9,humidity:78,points:[]},
 {city:'Makueni',region:'Kenya',field:'',temp:28,weather:'Mostly sunny',rain:15,wind:16,humidity:53,points:[]},
 {city:'Soubré',region:'Côte d’Ivoire',field:'',temp:30,weather:'Partly cloudy',rain:35,wind:11,humidity:75,points:[]}
];
const savedPurnea = Object.freeze(saved);
export function hasSavedEvidence(area) {
 return area?.city === 'Purnea' && area?.region === 'Bihar' && !area.field && !area.points?.length && area.mapSource!=='google' && !area.geoBounds && !area.center;
}
export function areaBrief(area) {
 if (!hasSavedEvidence(area)) return null;
 const {sat,advisory}=savedPurnea;
 const date=sat.captured_at.slice(0,10);
 return {
  date,
  facts:[
   ['Vegetation', 'Mean NDVI '+sat.mean_ndvi.toFixed(3)+' · '+sat.valid_ndvi_pct_of_area.toFixed(1)+'% usable area. One scene cannot establish a trend.'],
   ['Surface water', 'None detected in this optical scene. This does not rule out flooding.'],
   ['Soil', 'No estimate available: SoilGrids did not respond during the saved run.'],
   ['Weather', 'Saved IMD forecast for '+advisory.valid_date+': '+advisory.forecast+'. Not live weather.'],
  ],
  sources:[
   {name:'Sentinel-2 scene',url:sat.item_url,note:'Captured '+date},
   {name:'IMD district bulletin',url:advisory.source_url,note:'Issued '+advisory.issued+' · rolling source link'},
  ],
 };
}

export function replyFor(question) {
 const q=question.trim().toLowerCase();
 const {sat,advisory}=savedPurnea;
 const stamp=sat.captured_at.slice(0,10);
 const veg={name:'Sentinel-2 scene',url:sat.item_url,date:stamp,note:'Original observation'};
 const imd={name:'IMD district bulletin',url:advisory.source_url,date:advisory.issued,note:'Rolling source link; the saved bulletin was for 19 Dec 2026'};
 const ndvi='The '+stamp+' Sentinel-2 scene had mean NDVI '+sat.mean_ndvi.toFixed(3)+' across '+sat.valid_ndvi_pct_of_area.toFixed(1)+'% usable area. One scene cannot establish a trend or diagnose drought.';
 if(/flood|surface water|standing water|inundat/.test(q)){
   return {body:'No optical surface water was detected in the assessed Purnea box on '+stamp+'. That does not confirm the absence of flooding.',sources:[veg]};
 }
 if(/soil|fertili[sz]|clay/.test(q)){
   return {body:'SoilGrids was unavailable during this saved run. There is no soil estimate or field sample to report.',sources:[]};
 }
 if(/forecast|weather|rain|wind|fog|advisory/.test(q)){
   return {body:'Saved district forecast for '+advisory.valid_date+': '+advisory.forecast+'. This is neither live weather nor a farm observation.',sources:[imd]};
 }
 if(/dry|ndvi|sentinel|satellite|vegetation|crop|change|green|report|health/.test(q)){
   return {body:ndvi,sources:[veg]};
 }
 return {body:'This preview can replay the saved Purnea evidence. Try asking about NDVI, surface water, soil, or the saved weather bulletin.',sources:[]};
}
