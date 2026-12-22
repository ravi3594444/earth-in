import React, {lazy, Suspense, useLayoutEffect, useRef, useState} from 'react';
import {Icon, Mascot, areaName} from './chrome.jsx';
import {MiniMap} from './area-map.jsx';
import {hasSavedEvidence} from './evidence.js';
import {askCloudy} from './api.js';
const PilotDialog=lazy(()=>import('./pilot-dialog.jsx'));

const demo='What did Sentinel-2 see?';

export function Chat({area, map, messages, setMessages, text, setText, pilotCode}) {
  const feed=useRef(null);
  const input=useRef(null);
  const request=useRef(null);
  const restoreFocus=useRef(false);
  const [busy,setBusy]=useState(false);
  const [challenge,setChallenge]=useState(null);
  const [retry,setRetry]=useState(null);
  useLayoutEffect(()=>{
    if(messages.length&&feed.current)feed.current.scrollTop=feed.current.scrollHeight;
  },[messages]);
  useLayoutEffect(()=>()=>request.current?.abort(),[]);

  useLayoutEffect(()=>{
    if(!busy&&!challenge&&restoreFocus.current){
      restoreFocus.current=false;
      input.current?.focus({preventScroll:true});
    }
  },[busy,challenge]);

  function finish(job, reply) {
    restoreFocus.current=true;
    setChallenge(null);
    setMessages(current=>[...current,{role:'user',body:job.body,area:job.label},{role:'assistant',...reply}]);
    setText('');
  }

  async function run(job, code, insideDialog=false) {
    if(request.current)return;
    const controller=new AbortController();
    request.current=controller;
    setBusy(true);
    setRetry(null);
    try {
      const reply=await askCloudy(job.body,fetch,{pilotCode:code,signal:controller.signal});
      if(controller.signal.aborted)return;
      pilotCode.current=code;
      finish(job,reply);
    } catch(error) {
      if(controller.signal.aborted)return;
      if(error.status===401) {
        pilotCode.current='';
        setChallenge({job,error:insideDialog?'That code didn’t work. Try again.':''});
        return;
      }
      finish(job,{body:error.message,note:'Report failed · no sample shown',runId:error.runId});
      setRetry(job);
    } finally {
      if(!controller.signal.aborted) {
        request.current=null;
        setBusy(false);
      }
    }
  }

  function send(value) {
    const body=value.trim().slice(0,300);
    if(!body||busy||challenge||request.current)return;
    const job={body,label:areaName(area)};
    if(!hasSavedEvidence(area)){
      setRetry(null);
      finish(job,{
        body:area.field?'The selected boundary is not connected to live measurements yet.':
          `Live reports aren’t available for ${job.label} yet. Select the public Purnea area to test a report.`,
        note:'Area not connected',
      });
      return;
    }
    setText(body);
    void run(job,pilotCode.current);
  }

  function cancelAccess() {
    if(request.current)return;
    restoreFocus.current=true;
    setChallenge(null);
  }

  return <section className="chat-view" aria-label="Agent chat">
    <div className="chat-body" ref={feed}><MiniMap area={area} onOpen={map}/>
      {messages.length?<div className="thread" aria-live="polite">{messages.map((m,index)=>
        m.role==='user'?<div key={index} className="message user-msg"><b className="message-area">{m.area}</b><p>{m.body}</p></div>:
        <div key={index} className="message ai-msg"><div className="ai-avatar"><Mascot/></div><div><p>{m.body}</p>
          {m.sources?.length?<details className="cloudy-evidence"><summary>View evidence</summary>{m.sources.map(x=>
            <div key={x.url}><a target="_blank" rel="noopener noreferrer" href={x.url}>{x.name}</a> <small>{x.date} · {x.note}</small></div>
          )}</details>:null}<small className="reply-note">{m.note||'Cloudy preview'}{m.runId?` · Run ${m.runId}`:''}</small>
        </div></div>
      )}</div>:<div className="welcome"><div className="scene"><Mascot className="sculpture" alt="White cloud mascot with a mint sprout"/></div><h1 className="chat-greeting">What would you like to know?</h1></div>}
      {busy&&!challenge?<p className="reply-note" role="status">Checking area evidence…</p>:null}
      {retry?<button className="secondary retry-report" type="button" onClick={()=>void run(retry,pilotCode.current)}>Retry report for {retry.label}</button>:null}
    </div><form className="composer" onSubmit={e=>{e.preventDefault();send(text);}}>
      <div className="composer-top">
        <button className="area-chip" type="button" aria-label="Change the area for this chat" onClick={map}><Icon name="pin"/><span>{areaName(area)}</span><Icon name="down"/></button>
        {messages.length?null:<button className="area-chip demo-prompt" type="button" disabled={busy} onClick={()=>send(demo)}>Try: {demo}</button>}
      </div><div className="composer-row">
        <input ref={input} name="message" maxLength={300} aria-label="Message Earth" placeholder="Message Earth…" autoComplete="off" value={text} readOnly={busy||Boolean(challenge)} onChange={e=>setText(e.target.value)}/>
        <button className="send" type="submit" aria-label="Send message" disabled={busy||Boolean(challenge)||!text.trim()}><Icon name="send"/></button>
      </div>
    </form>
    {challenge?<Suspense fallback={<p role="status">Opening access dialog…</p>}><PilotDialog busy={busy} error={challenge.error} onCancel={cancelAccess} onSubmit={code=>void run(challenge.job,code,true)}/></Suspense>:null}
  </section>;
}
