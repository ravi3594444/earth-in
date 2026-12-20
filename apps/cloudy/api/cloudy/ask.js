import {timingSafeEqual} from 'node:crypto';

const BACKEND = 'https://ravi8084-deer.hf.space/api/cloudy/ask';
export function sameKey(given, expected) {
  const a=Buffer.from(given), b=Buffer.from(expected);
  return a.length===b.length && timingSafeEqual(a,b);
}

export async function proxyReport(req, res, env=process.env, request=fetch) {
  res.setHeader('Cache-Control','no-store');
  if(req.method!=='POST'){
    res.setHeader('Allow','POST');
    return res.status(405).json({detail:'Use POST.'});
  }
  const hf=env.CLOUDY_HF_READ_TOKEN, pilot=env.CLOUDY_PILOT_ACCESS_CODE;
  if(!hf||!pilot||pilot.length<24)return res.status(503).json({detail:'Cloudy pilot credentials are not configured.'});
  if(!sameKey(String(req.headers['x-cloudy-pilot-code']??''),pilot))
    return res.status(401).json({detail:'A valid Cloudy pilot access code is required.'});
  const data=req.body;
  if(!data||typeof data!=='object'||data.area_id!=='purnea-public'||typeof data.question!=='string'||!data.question.trim()||data.question.length>300)
    return res.status(422).json({detail:'Select the public Purnea area and enter a question of at most 300 characters.'});
  try {
    const result=await request(BACKEND,{
      method:'POST', redirect:'error', signal:AbortSignal.timeout(230000),
      headers:{authorization:'Bearer '+hf,'content-type':'application/json'},
      body:JSON.stringify({area_id:'purnea-public',question:data.question.trim()}),
    });
    if(result.status===429)return res.status(429).json({detail:'Cloudy is busy. Try again shortly.'});
    if(!result.ok)return res.status(502).json({detail:'The private Cloudy backend did not finish. No sample was substituted.'});
    const report=await result.json();
    if(report.mode!=='live'||typeof report.answer!=='string')throw Error('unexpected response');
    return res.status(200).json(report);
  } catch {
    return res.status(502).json({detail:'The private Cloudy backend is unavailable. No sample was substituted.'});
  }
}
export default function handler(req,res) { return proxyReport(req,res); }
