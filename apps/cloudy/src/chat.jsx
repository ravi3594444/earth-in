import React, {useLayoutEffect, useRef, useState} from 'react';
import {Icon, Mascot, areaName} from './chrome.jsx';
import {MiniMap} from './area-map.jsx';
import {hasSavedEvidence} from './evidence.js';
import {askCloudy} from './api.js';

const demo='What did Sentinel-2 see?';
export function Chat({area, map, messages, setMessages, text, setText}) {
  const feed=useRef(null);
  const input=useRef(null);
  useLayoutEffect(()=>{
    if(messages.length&&feed.current)feed.current.scrollTop=feed.current.scrollHeight;
  },[messages]);
  const [busy,setBusy]=useState(false);
  async function send(value) {
    const body=value.trim().slice(0,300);
    if(!body||busy)return;
    const label=areaName(area);
    setMessages(current=>[...current,{role:'user',body,area:label}]);
    setText('');
    if(!hasSavedEvidence(area)){
      setMessages(current=>[...current,{role:'assistant',body:'Only the public Purnea area is connected in staging. A drawn field cannot be measured.',note:'Area not connected'}]);
      input.current?.focus({preventScroll:true});
      return;
    }
    setBusy(true);
    let reply;
    try {reply=await askCloudy(body);}
    catch(e){reply={body:e.message,note:'Request failed · no sample shown'};}
    finally {setBusy(false);}
    setMessages(current=>[...current,{role:'assistant',...reply}]);
    input.current?.focus({preventScroll:true});
  }
  return <section className="chat-view" aria-label="Agent chat">
    <div className="chat-body" ref={feed}><MiniMap area={area} onOpen={map}/>
      {messages.length?<div className="thread" aria-live="polite">{messages.map((m,index)=>
        m.role==='user'?<div key={index} className="message user-msg"><b className="message-area">{m.area}</b><p>{m.body}</p></div>:
        <div key={index} className="message ai-msg"><div className="ai-avatar"><Mascot/></div><div><p>{m.body}</p>
          {m.sources?.length?<details className="cloudy-evidence"><summary>View evidence</summary>{m.sources.map(x=>
            <div key={x.url}><a target="_blank" rel="noopener noreferrer" href={x.url}>{x.name}</a> <small>{x.date} · {x.note}</small></div>
          )}</details>:null}<small className="reply-note">{m.note||'Cloudy preview'}</small>
        </div></div>
      )}</div>:<div className="welcome"><div className="scene"><Mascot className="sculpture" alt="White cloud mascot with a mint sprout"/></div><h1 className="chat-greeting">What would you like to know?</h1></div>}
    {busy?<p className="reply-note" role="status">Checking area evidence…</p>:null}
    </div><form className="composer" onSubmit={e=>{e.preventDefault();send(text);}}>
      <div className="composer-top">
        <button className="area-chip" type="button" aria-label="Change the area for this chat" onClick={map}><Icon name="pin"/><span>{areaName(area)}</span><Icon name="down"/></button>
        {messages.length?null:<button className="area-chip demo-prompt" type="button" onClick={()=>send(demo)}>Try: {demo}</button>}
      </div><div className="composer-row">
        <input ref={input} name="message" maxLength={300} aria-label="Message Earth" placeholder="Message Earth…" autoComplete="off" value={text} onChange={e=>setText(e.target.value)}/>
        <button className="send" type="submit" aria-label="Send message" disabled={busy||!text.trim()}><Icon name="send"/></button>
      </div>
    </form>
  </section>;
}
