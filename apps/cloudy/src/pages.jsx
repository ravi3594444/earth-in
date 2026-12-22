import React from 'react';
import {Badge, Icon, Mascot, areaName, areaDesc} from './chrome.jsx';
import {MapArt, MiniMap} from './area-map.jsx';
import {areaBrief} from './evidence.js';

export function Weather({area,map}) {
  if(area.mapSource==='google')return <section className="page today-view"><div className="page-intro"><div><span className="tiny-label">LOCAL CONDITIONS</span><h1>Today in {area.city}</h1><p>Live weather is not connected for this selection yet.</p></div><button type="button" className="secondary" onClick={map}><Icon name="pin"/> Change area</button></div></section>;
  const metrics=[['drop','Rain today',area.rain+'%'],['wind','Wind',area.wind+' km/h'],['cloud','Humidity',area.humidity+'%']];
  return <section className="page today-view"><div className="page-intro">
    <div><span className="tiny-label">LOCAL CONDITIONS</span><h1>Today in {area.city}</h1><p>Weather for {areaName(area)}.</p></div>
    <button type="button" className="secondary" onClick={map}><Icon name="pin"/> Change area</button>
  </div><div className="weather-hero"><div><span className="tiny-label">RIGHT NOW · SAMPLE</span><b>{area.temp}°</b><h2>{area.weather}</h2><p>High {area.temp+2}° · Low {area.temp-8}°</p></div><Mascot className="weather-cloud"/></div>
    <div className="metrics">{metrics.map(([i,label,val])=><div className="stat" key={i}><span className="green-icon"><Icon name={i}/></span><div><small>{label}</small><b>{val}</b></div></div>)}</div>
    <div className="page-card saved-preview"><div><span className="tiny-label">MAP CONTEXT</span><h2>{areaName(area)}</h2><p>Search for a place or mark a field on the map.</p>
      <button type="button" className="secondary" onClick={map}><Icon name="map"/> Open map</button>
    </div><MiniMap area={area} onOpen={map}/></div>
  </section>;
}
export function SavedAreas({area,saved,map,onSelect}) {
  return <section className="page"><div className="page-intro">
    <div><span className="tiny-label">YOUR PLACES</span><h1>Saved areas</h1><p>Pick a place to use in weather and chat.</p></div>
    <button type="button" className="primary" onClick={map}><Icon name="plus"/> Add area</button>
  </div><div className="list" aria-label="Saved places">{saved.map(a=><button key={a.city+'|'+a.field} type="button" className="page-card list-row" onClick={()=>onSelect(a)}>
    <div className="list-thumbnail"><MapArt points={a.points}/></div><div><h2>{areaName(a)}</h2><p>{areaDesc(a)}</p></div>
    {area.city===a.city&&area.field===a.field?<Badge>Active</Badge>:null}<Icon name="right"/>
  </button>)}</div></section>;
}
export function Briefs({area, onAsk}) {
  const brief=areaBrief(area);
  return <section className="page"><div className="page-intro"><div><span className="tiny-label">REFERENCE</span><h1>Area briefs</h1>
    <p>What the available evidence says about your selected area.</p></div><Badge>{brief?'Saved evidence':'No saved evidence'}</Badge></div>
    <article className="page-card brief"><span className="green-icon"><Icon name="report"/></span><h2>{areaName(area)}</h2>
      {brief?<>
        <p>{areaDesc(area)} · Public area, not a farm parcel · Satellite image captured {brief.date}</p>
        <dl>{brief.facts.map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
        <details className="cloudy-evidence"><summary>View sources</summary>{brief.sources.map(source=>
          <div key={source.url}><a href={source.url} target="_blank" rel="noopener noreferrer">{source.name}</a> <small>{source.note}</small></div>
        )}</details>
      </>:<p>This preview only has a verified observation for the public Purnea area. Other places and drawn fields do not have a report yet.</p>}
      <p><button type="button" className="primary" onClick={onAsk}><Icon name="chat"/> Ask about this area</button></p>
    </article></section>;
}
