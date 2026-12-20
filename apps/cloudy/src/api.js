// Provider keys never enter the client bundle. The pilot code lives in tab memory only.
let pilotCode="";
export async function askCloudy(question, fetcher=fetch) {
  let response;
  try {
    const send=()=>fetcher('/api/cloudy/ask',{
      method:'POST',
      headers:{'Content-Type':'application/json',...(pilotCode?{'X-Cloudy-Pilot-Code':pilotCode}:{})},
      body:JSON.stringify({area_id:'purnea-public',question}),
      signal:AbortSignal.timeout(245000),
    });
    response=await send();
    if(response.status===401&&typeof window!=='undefined'){
      pilotCode=window.prompt('Enter your Cloudy pilot access code')?.trim()??'';
      if(pilotCode)response=await send();
    }
  } catch {
    throw Error('Could not reach Cloudy staging. No sample was substituted.');
  }
  const data=await response.json().catch(()=>null);
  if(!response.ok||!data||!['live','saved_demo'].includes(data.mode)||typeof data.answer!=='string'||!data.answer.trim()){
    throw Error(typeof data?.detail==='string'?data.detail:'Cloudy staging did not return a report. No sample was substituted.');
  }
  return {
    body:data.answer, sources:Array.isArray(data.evidence)?data.evidence:[],
    note:(data.mode==='live'?'Live source lookup':'Saved demo · no live providers')+' · '+data.scope,
  };
}
