import React, {useState} from 'react';
import {Icon, areaName, areaDesc} from './chrome.jsx';
import {samplePlaces} from './evidence.js';
import {GoogleAreaMap,hasGoogleMaps} from './google-area-map.jsx';

const normal = value => value.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
const svgPoints = points => points.map(p=>p.join(',')).join(' ');

export function MapArt({points=[], large=false}) {
  return <svg className={'base-map'+(large?' large-map':'')} viewBox="0 0 340 378" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
    <use href="#art-terrain" width="340" height="378"/><polygon points={points.length>=3?svgPoints(points):''} className="polygon"/>
  </svg>;
}
export function MiniMap({area, onOpen}) {
  return <button type="button" className="mini-map" aria-label="Open area map" onClick={onOpen}>
    <MapArt points={area.points}/><span className="mini-expand"><Icon name="expand"/></span><span className="mini-name"><Icon name="pin"/>{areaName(area)}</span><span className="mini-preview-label">Map preview</span>
  </button>;
}
export function AreaMap(props) {
  const [fallback,setFallback]=useState(false);
  return hasGoogleMaps&&!fallback?<GoogleAreaMap {...props} onFallback={()=>setFallback(true)}/>:<ExampleAreaMap {...props}/>;
}
function ExampleAreaMap({area, onClose, onUse}) {
  const [pending,setPending]=useState(area);
  const [query,setQuery]=useState('');
  const [showResults,setShowResults]=useState(false);
  const [drawing,setDrawing]=useState(false);
  const [draft,setDraft]=useState([]);
  const active=drawing?draft:(pending.points??[]);
  const matches=samplePlaces.filter(item=>normal(item.city+' '+item.region+' '+item.field).includes(normal(query.trim())));
  function select(place) {
    setPending(place);setQuery(place.city);setShowResults(false);setDrawing(false);setDraft([]);
  }
  function addPoint(e) {
    if(!drawing||draft.length>=24)return;
    const matrix=e.currentTarget.getScreenCTM();
    if(!matrix)return;
    const point=new DOMPoint(e.clientX,e.clientY).matrixTransform(matrix.inverse());
    const x=Math.round(point.x),y=Math.round(point.y);
    if(x<1||x>339||y<1||y>377||draft.some(([px,py])=>Math.hypot(px-x,py-y)<7))return;
    setDraft([...draft,[x,y]]);
  }
  return <section className="map-panel" aria-label="Expanded area map" onClick={e=>{if(!e.target.closest('.float-card'))setShowResults(false);}}>
    <div className="map-head"><div><small>AREA MAP</small><h2>Select a place</h2></div><button type="button" className="round map-panel-close" aria-label="Close area map" onClick={onClose}><Icon name="close"/></button></div>
    <div className="map-frame"><MapArt points={active} large/>
      <svg className={'tap-map'+(drawing?' drawing':'')} viewBox="0 0 340 378" preserveAspectRatio="xMidYMid slice" aria-label="Illustrative map. Tap to set boundary corners." onClick={addPoint}>
        <g>{drawing && active.length===2?<polyline points={svgPoints(active)} className="draft-stroke"/>:null}
         {active.map(([x,y],i)=><circle key={i} cx={x} cy={y} r={3.6} className="vertex"/>)}</g>
      </svg>
      <div className="float-card"><label className="searchbox"><Icon name="search"/>
        <input name="place" aria-label="Search a city or area" autoComplete="off" placeholder="Find a city or farm" value={query}
          onFocus={()=>setShowResults(true)} onChange={e=>{setQuery(e.target.value);setShowResults(true);}}
          onKeyDown={e=>{
            if(e.key==='Enter'&&showResults&&matches[0]) {e.preventDefault();select(matches[0]);}
            if(e.key==='Escape'&&showResults){e.stopPropagation();setShowResults(false);e.currentTarget.blur();}
          }}/>
      </label><div className="place-results" hidden={!showResults}>
        {matches.length?matches.map(p=><button key={p.city} type="button" onClick={()=>select(p)}>{p.city}, {p.region}</button>):<small>Try Purnea, Bekwai, Makueni, or Soubré.</small>}
      </div><div className="float-place"><span className="green-icon"><Icon name="pin"/></span><div><b>{areaName(pending)}</b><small>{areaDesc(pending)}</small></div></div></div>
      <span className="map-credit">Illustrative map</span>
      {drawing?<span className="drawing-tip">Tap at least 3 corners</span>:null}
    </div><div className="map-footer"><div className="map-selection"><span className="green-icon"><Icon name={drawing?'pen':'field'}/></span><div>
      <b>{drawing?'Draw your boundary':areaName(pending)}</b><small>{drawing?(draft.length?draft.length+' corners marked':'Tap to add corners'):(pending.field?'Farm boundary selected':'Place selected')}</small>
    </div></div><div className="map-actions">{drawing?<>
      <button type="button" className="secondary" onClick={()=>draft.length?setDraft(draft.slice(0,-1)):setDrawing(false)}><Icon name="reset"/> Undo</button>
      <button type="button" className="primary" disabled={draft.length<3} onClick={()=>onUse({...pending,field:'My field',points:draft})}>Use boundary</button>
    </>:<>
      <button type="button" className="secondary" onClick={()=>{setDrawing(true);setDraft([]);}}><Icon name="pen"/> Draw area</button>
      <button type="button" className="primary" onClick={()=>onUse(pending)}>Use this area</button>
    </>}</div></div>
  </section>;
}
