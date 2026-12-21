export class CloudyRequestError extends Error {
  constructor(message, status=0, runId=null) {
    super(message);
    this.name='CloudyRequestError';
    this.status=status;
    this.runId=runId;
  }
}

// Callers own the pilot credential in memory. The API client never prompts or retries.
export async function askCloudy(question, fetcher=fetch, {pilotCode='', signal}={}) {
  let response;
  try {
    const timeout=AbortSignal.timeout(245000);
    response=await fetcher('/api/cloudy/ask',{
      method:'POST',
      headers:{'Content-Type':'application/json',...(pilotCode?{'X-Cloudy-Pilot-Code':pilotCode}:{})},
      body:JSON.stringify({area_id:'purnea-public',question}),
      signal:signal?AbortSignal.any([signal,timeout]):timeout,
    });
  } catch (error) {
    if(signal?.aborted)throw error;
    throw new CloudyRequestError('Could not reach Cloudy staging. No sample was substituted.');
  }
  const data=await response.json().catch(()=>null);
  if(!response.ok||!data||!['live','saved_demo'].includes(data.mode)||typeof data.answer!=='string'||!data.answer.trim()){
    throw new CloudyRequestError(
      typeof data?.detail==='string'?data.detail:'Cloudy staging did not return a report. No sample was substituted.',
      response.status,
      response.headers.get('X-Cloudy-Run-Id'),
    );
  }
  return {
    body:data.answer, sources:Array.isArray(data.evidence)?data.evidence:[],
    note:(data.mode==='live'?'Live source lookup':'Saved demo · no live providers')+' · '+data.scope,
  };
}
