import React from 'react';

export const nav = [
  ['ask','chat','Ask Earth'], ['today','sun','Today'],
  ['areas','map','Saved areas'], ['reports','report','Area briefs'],
];
export const areaName = area => area.field || area.city;
export const areaDesc = area => area.field ? area.city+', '+area.region : area.region;
export function Icon({name}) {
  return <svg className="icon" aria-hidden="true"><use href={'#art-'+name}/></svg>;
}
export function Mascot({className='', alt=''}) {
  return <img className={className} src="/assets/sprout-cloud.webp" alt={alt} draggable={false}/>;
}
export function Badge({children}) {
  return <span className="badge">{children}</span>;
}
export function Sidebar({route, menu, go, closeMenu, newChat}) {
  return <aside id="earth-sidebar" className={'sidebar'+(menu?' menu-open':'')} aria-label="App menu">
    <div className="brand"><span><Icon name="sprout"/></span><div><b>Earth Monitor</b><small>WORKSPACE</small></div>
      <button className="round close-menu" type="button" data-menu-close="" aria-label="Close menu" onClick={closeMenu}><Icon name="close"/></button>
    </div>
    <button className="new-chat" type="button" onClick={newChat}><Icon name="plus"/> New chat</button>
    <p className="side-label">Workspace</p><nav>{nav.map(([id,icon,label])=>
      <button key={id} type="button" className={'nav-link'+(route===id?' current':'')} aria-current={route===id?'page':undefined} onClick={()=>go(id)}><Icon name={icon}/>{label}</button>
    )}</nav>
    <div className="side-foot"><div className="sp-dot"/><div><b>Prototype</b><small>Private pilot · map on demand</small></div></div>
  </aside>;
}
export function TopBar({route, menu, toggleMenu, collapsed, toggleSidebar, mapOpen, toggleMap}) {
  const sidebarLabel=collapsed?'Expand sidebar':'Collapse sidebar';
  return <header className="topbar"><div className="bar-title">
    <button type="button" className="round menu-button" data-menu="" aria-label="Open menu" aria-controls="earth-sidebar" aria-expanded={menu} onClick={toggleMenu}><Icon name="menu"/></button>
    <button type="button" className="round desktop-sidebar-toggle" aria-controls="earth-sidebar" aria-expanded={!collapsed} aria-label={sidebarLabel} title={sidebarLabel} onClick={toggleSidebar}>
      <svg className="icon" aria-hidden="true" viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M9 5v14"/></svg>
    </button>
    <div><b>{nav.find(([id])=>id===route)[2]}</b><small>{route!=='ask'?'EARTH MONITOR':null}</small></div>
  </div><div className="bar-end">
    <Badge>Private staging</Badge>
    <button type="button" className="round desktop-map-toggle" aria-label={mapOpen?'Close map':'Open area map'} aria-expanded={mapOpen} onClick={toggleMap}><Icon name={mapOpen?'close':'map'}/></button>
    {mapOpen?<button type="button" className="round mobile-map-close" aria-label="Close map" onClick={toggleMap}><Icon name="close"/></button>:null}
  </div></header>;
}
export function MobileStatus() {
  return <div className="status"><b>9:41</b><span><Icon name="wifi"/><Icon name="battery"/></span></div>;
}
