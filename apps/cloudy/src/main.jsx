import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {MobileStatus, Sidebar, TopBar, nav} from './chrome.jsx';
import {Chat} from './chat.jsx';
import {AreaMap} from './area-map.jsx';
import {Briefs, SavedAreas, Weather} from './pages.jsx';
import {samplePlaces} from './evidence.js';
import {persistedAreas} from './map-selection.js';
import symbols from './symbols.js';
import './theme.css';
import './controls.css';

const sidebarKey='earth-desktop-sidebar';
const areasKey='earth-prototype-v2';
const params=new URLSearchParams(location.search);

function load(key, fallback, read=v=>v) {
  try { return read(localStorage.getItem(key))??fallback; } catch { return fallback; }
}
function save(key,value) {
  try { localStorage.setItem(key,value); } catch { /* Remain usable if storage is blocked. */ }
}

function App() {
  const [places,setPlaces]=useState(()=>{
    const stored=load(areasKey,{},JSON.parse);
    return {area:stored.area?.city?stored.area:samplePlaces[0],saved:Array.isArray(stored.saved)?stored.saved:samplePlaces.slice(0,2)};
  });
  const [route,setRoute]=useState(()=>nav.some(([id])=>id===params.get('view'))?params.get('view'):'ask');
  const [collapsed,setCollapsed]=useState(()=>load(sidebarKey,false,value=>value==='collapsed'));
  const [menu,setMenu]=useState(false);
  const [mapOpen,setMapOpen]=useState(()=>params.get('map')==='1');
  const [messages,setMessages]=useState([]);
  const [text,setText]=useState('');
  const [epoch,setEpoch]=useState(0);
  const epochRef=useRef(0);
  const pilotCode=useRef('');
  const root=useRef(null), menuFocus=useRef(false);
  const {area,saved}=places;
  useEffect(()=>save(areasKey,JSON.stringify(persistedAreas(places,samplePlaces))),[places]);
  useEffect(()=>save(sidebarKey,collapsed?'collapsed':'expanded'),[collapsed]);
  useLayoutEffect(()=>{
    if(!menuFocus.current)return;
    root.current?.querySelector(menu?'[data-menu-close]':'[data-menu]')?.focus({preventScroll:true});
    menuFocus.current=false;
  },[menu]);
  useEffect(()=>{
    function escape(e) {
      if(e.key!=='Escape'||e.defaultPrevented||document.querySelector('dialog[open]'))return;
      if(menu){menuFocus.current=true;setMenu(false);}
      else if(mapOpen)setMapOpen(false);
    }
    document.addEventListener('keydown',escape);
    return ()=>document.removeEventListener('keydown',escape);
  },[menu,mapOpen]);
  function go(next) {setRoute(next);setMapOpen(false);setMenu(false);}
  function toggleMap() {setMenu(false);setMapOpen(open=>!open);}
  function toggleMenu() {menuFocus.current=true;setMenu(open=>!open);}
  function closeMenu() {menuFocus.current=true;setMenu(false);}
  function newChat() {epochRef.current+=1;setEpoch(epochRef.current);setMessages([]);setText('');go('ask');}
  function useArea(next) {
    setPlaces(({saved:current})=>{
      const index=current.findIndex(item=>item.city===next.city&&item.field===next.field);
      return {area:next,saved:index<0?[...current,next]:current.map((item,i)=>i===index?next:item)};
    });
    setMapOpen(false);
  }
  const layouts={
    ask:<Chat key={epoch} pilotCode={pilotCode} area={area} map={toggleMap} messages={messages} setMessages={update=>{if(epochRef.current===epoch)setMessages(update);}} text={text} setText={setText}/>,
    today:<Weather area={area} map={toggleMap}/>,
    areas:<SavedAreas area={area} saved={saved} map={toggleMap} onSelect={next=>setPlaces(p=>({...p,area:next}))}/>,
    reports:<Briefs area={area} onAsk={()=>go('ask')}/>,
  };
  return <>
    {/* Trusted, bundled SVG sprite only. No external or user content is inserted as HTML. */}
    <div id="symbols" aria-hidden="true" dangerouslySetInnerHTML={{__html:symbols}}/>
    <div className={'workspace'+(mapOpen?' map-open':'')+(collapsed?' sidebar-collapsed':'')} ref={root}>
      <MobileStatus/><Sidebar route={route} menu={menu} go={go} closeMenu={closeMenu} newChat={newChat}/>
      {menu?<button className="backdrop" type="button" aria-label="Dismiss menu" onClick={closeMenu}/>:null}
      <div className="main">
        <TopBar route={route} menu={menu} toggleMenu={toggleMenu} collapsed={collapsed} toggleSidebar={()=>setCollapsed(v=>!v)} mapOpen={mapOpen} toggleMap={toggleMap}/>
        <div className={'work-area route-'+route}><div className="main-pane">{layouts[route]}</div>
          {mapOpen?<AreaMap area={area} onClose={()=>setMapOpen(false)} onUse={useArea}/>:null}
        </div>
      </div>
    </div>
  </>;
}
createRoot(document.getElementById('app')).render(<App/>);
