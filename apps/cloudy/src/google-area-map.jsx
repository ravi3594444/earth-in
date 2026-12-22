import React,{useEffect,useRef,useState} from 'react';
import {setOptions,importLibrary} from '@googlemaps/js-api-loader';
import {Icon,areaName,areaDesc} from './chrome.jsx';
import {samplePlaces} from './evidence.js';
import {PILOT_CENTER,PUBLIC_PILOT_BBOX,validPoint,rectangleBounds} from './map-selection.js';

const googleKey=import.meta.env.VITE_GOOGLE_MAPS_API_KEY;
let loadPromise;
function loadMaps(){
  if(!loadPromise){
    setOptions({key:googleKey,v:'quarterly'});
    loadPromise=importLibrary('maps');
  }
  return loadPromise;
}
export const hasGoogleMaps=Boolean(googleKey);
const pilotBounds={west:PUBLIC_PILOT_BBOX[0],south:PUBLIC_PILOT_BBOX[1],east:PUBLIC_PILOT_BBOX[2],north:PUBLIC_PILOT_BBOX[3]};

export function GoogleAreaMap({area,onClose,onUse,onFallback}) {
  const canvas=useRef(null),search=useRef(null),instance=useRef(null);
  const [pending,setPending]=useState(area);
  const [availability,setAvailability]=useState('loading');
  const [placesError,setPlacesError]=useState(false);
  const [corners,setCorners]=useState(null);
  const [tip,setTip]=useState('');
  const drawing=useRef(false),first=useRef(null);
  const initial=useRef(area);
  useEffect(()=>{
    let disposed=false,map,rect,clickListener,tilesListener,autocomplete,selectHandler,errorHandler;
    let loadTimer;
    const previousAuth=window.gm_authFailure;
    const fail=()=>{
      if(!disposed){setAvailability('error');setTip('Map authorization failed. Check the key, billing and allowed website.');}
    };
    window.gm_authFailure=fail;
    async function boot(){
      try{
        const {Map,Rectangle}=await loadMaps();
        if(disposed)return;
        const existing=initial.current;
        const center=validPoint(existing.center)?existing.center:PILOT_CENTER;
        map=new Map(canvas.current,{center,zoom:15,mapTypeId:'hybrid',mapTypeControl:true,
          streetViewControl:false,fullscreenControl:false,clickableIcons:false,gestureHandling:'cooperative'});
        rect=new Rectangle({map,visible:false,clickable:false,strokeColor:'#e8f5bf',strokeOpacity:1,strokeWeight:2,
          fillColor:'#38a066',fillOpacity:.18});
        instance.current={map,rect};
        const bounds=existing.geoBounds||(existing.city==='Purnea'&&existing.region==='Bihar'&&!existing.field&&!existing.mapSource?pilotBounds:null);
        if(bounds){rect.setOptions({bounds,visible:true});map.fitBounds(bounds,32);}
        tilesListener=map.addListener('tilesloaded',()=>{if(!disposed){clearTimeout(loadTimer);setAvailability(v=>v==='error'?v:'ready');}});
        clickListener=map.addListener('click',event=>{
          if(!drawing.current||!event.latLng)return;
          const p=event.latLng.toJSON();
          if(!validPoint(p))return;
          if(!first.current){
            first.current=p;setCorners([p]);setTip('Tap the opposite corner of your area.');return;
          }
          const bounds=rectangleBounds(first.current,p);
          if(!bounds){setTip('Choose a non-empty rectangle no wider than 0.25° per side.');return;}
          rect.setOptions({bounds,visible:true});
          setCorners([first.current,p]);setTip('Area selected. This is a map selection, not a measured farm boundary.');
          drawing.current=false;
        });
        try{
          const {PlaceAutocompleteElement}=await importLibrary('places');
          if(disposed)return;
          autocomplete=new PlaceAutocompleteElement();
          autocomplete.setAttribute('aria-label','Search a city or area');
          autocomplete.placeholder='Find a city or area';
          search.current.replaceChildren(autocomplete);
          errorHandler=()=>{if(!disposed)setPlacesError(true);};
          selectHandler=async event=>{
            try{
              const prediction=event.placePrediction;
              const place=prediction.toPlace();
              await place.fetchFields({fields:['location','viewport']});
              if(disposed||!place.location)return;
              const loc=place.location.toJSON();
              if(!validPoint(loc))return;
              drawing.current=false;first.current=null;setCorners(null);setTip('');
              rect.setVisible(false);
              // Google content is display/navigation only; do not send to the report agent.
              setPending({city:prediction.text.toString(),region:'Google Maps search',field:'',points:[],
                mapSource:'google',center:loc});
              if(place.viewport)map.fitBounds(place.viewport,24);
              else {map.setCenter(loc);map.setZoom(16);}
            }catch{if(!disposed)setPlacesError(true);}
          };
          autocomplete.addEventListener('gmp-select',selectHandler);
          autocomplete.addEventListener('gmp-error',errorHandler);
        }catch{if(!disposed)setPlacesError(true);}
      }catch{fail();}
    }
    loadTimer=setTimeout(()=>{if(!disposed)setAvailability(v=>v==='loading'?'error':v);},18000);
    void boot();
    return ()=>{
      disposed=true;clearTimeout(loadTimer);instance.current=null;
      tilesListener?.remove();clickListener?.remove();rect?.setMap(null);
      if(autocomplete){autocomplete.removeEventListener('gmp-select',selectHandler);autocomplete.removeEventListener('gmp-error',errorHandler);autocomplete.remove();}
      if(window.gm_authFailure===fail)window.gm_authFailure=previousAuth;
    };
  },[]);
  function choosePilot(){
    const controller=instance.current;
    if(!controller)return;
    drawing.current=false;first.current=null;setCorners(null);setTip('');
    controller.rect.setOptions({bounds:pilotBounds,visible:true});controller.map.fitBounds(pilotBounds,28);
    setPending(samplePlaces[0]);
  }
  function begin(){
    if(!instance.current)return;
    instance.current.rect.setVisible(false);drawing.current=true;first.current=null;setCorners([]);
    setTip('Tap two opposite corners to select a rectangular area. Do not trace features from Google imagery.');
  }
  function undo(){
    if(!instance.current)return;
    instance.current.rect.setVisible(false);drawing.current=true;first.current=null;setCorners([]);
    setTip('Tap the first corner again.');
  }
  function useBoundary(){
    const bounds=corners?.length===2&&rectangleBounds(...corners);
    if(!bounds)return;
    onUse({...pending,city:pending.city||'Selected area',field:'My area',points:[],mapSource:'google',geoBounds:bounds,
      center:{lat:(bounds.north+bounds.south)/2,lng:(bounds.east+bounds.west)/2}});
  }
  return <section className="map-panel" aria-label="Expanded area map">
    <div className="map-head"><div><small>AREA MAP</small><h2>Select a place</h2></div><button type="button" className="round map-panel-close" aria-label="Close area map" onClick={onClose}><Icon name="close"/></button></div>
    <div className="google-map-search"><div ref={search} className="google-search-slot" aria-label="Google place search"/>
      {placesError?<small role="status">Place search unavailable. You can still navigate the map.</small>:null}
      <button className="secondary google-pilot" type="button" disabled={availability!=='ready'} onClick={choosePilot}>Public Purnea test area</button>
    </div>
    <div className="map-frame google-map-frame">
      <div ref={canvas} className="google-map-canvas" role="region" aria-label="Google Maps"/>
      {availability==='loading'?<div className="google-map-state" role="status">Loading Google Maps…</div>:null}
      {availability==='error'?<div className="google-map-state" role="alert"><b>Google Maps unavailable</b><small>{tip||'The map did not finish loading.'}</small><button type="button" className="secondary" onClick={onFallback}>Open example map</button></div>:null}
    </div>
    <div className="map-footer"><div className="map-selection"><span className="green-icon"><Icon name={corners?'pen':'field'}/></span><div><b>{corners?'Select rectangle':areaName(pending)}</b><small>{tip||areaDesc(pending)||'Select a location'}</small></div></div>
    <p className="google-map-note">Map for navigation only. Reports are currently limited to the public Purnea box. Other selections stay in this tab.</p>
    <div className="map-actions">{corners?<><button type="button" className="secondary" onClick={undo}>Reset</button><button type="button" className="primary" disabled={availability!=='ready'||corners.length!==2} onClick={useBoundary}>Use rectangle</button></>:<>
      <button type="button" className="secondary" disabled={availability!=='ready'} onClick={begin}><Icon name="pen"/> Select area</button>
      <button type="button" className="primary" disabled={availability!=='ready'} onClick={()=>onUse(pending)}>Use this area</button></>
    }</div></div>
    <small className="google-map-terms"><a href="https://maps.google.com/help/terms_maps/" target="_blank" rel="noreferrer">Google Maps terms</a> · <a href="https://policies.google.com/privacy" target="_blank" rel="noreferrer">Privacy</a></small>
  </section>;
}
