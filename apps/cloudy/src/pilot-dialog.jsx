import React, {useState} from 'react';
import {Dialog, DialogHeader} from '@astryxdesign/core/Dialog';
import {Theme} from '@astryxdesign/core/theme';
import {matchaTheme} from '@astryxdesign/theme-matcha/built';
import './pilot-dialog.css';

export default function PilotDialog({busy,error,onCancel,onSubmit}) {
  const [code,setCode]=useState('');
  function submit(event) {
    event.preventDefault();
    if(busy||!code.trim())return;
    const value=code.trim();
    setCode('');
    onSubmit(value);
  }
  return <Theme theme={matchaTheme} colorMode="light">
    <Dialog isOpen onOpenChange={open=>{if(!open&&!busy)onCancel();}} purpose="form" width={400}>
      <DialogHeader title="Cloudy pilot access"/>
      <form className="pilot-form" onSubmit={submit}>
        <p>Enter your access code to run a live report.</p>
        <label htmlFor="cloudy-pilot-code">Pilot access code</label>
        <input id="cloudy-pilot-code" type="password" autoComplete="off"
          aria-invalid={Boolean(error)} aria-describedby={error?'cloudy-pilot-error':undefined}
          value={code} onChange={e=>setCode(e.target.value)} readOnly={busy}/>
        {error?<p id="cloudy-pilot-error" className="pilot-error" role="alert">{error}</p>:null}
        {busy?<p role="status">Checking your access and running the report…</p>:null}
        <div className="pilot-actions">
          <button className="secondary" type="button" disabled={busy} onClick={onCancel}>Cancel</button>
          <button className="primary" type="submit" disabled={busy||!code.trim()}>Continue</button>
        </div>
      </form>
    </Dialog>
  </Theme>;
}
