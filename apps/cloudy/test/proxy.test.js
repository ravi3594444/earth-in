import test from 'node:test';
import assert from 'node:assert/strict';
import {proxyReport} from '../api/cloudy/ask.js';
const env={CLOUDY_HF_READ_TOKEN:'test-token',CLOUDY_PILOT_ACCESS_CODE:'a-long-dummy-pilot-code-000'};
function response(){return {setHeader(){},status(n){this.code=n;return this;},json(data){this.data=data;return this;}};}
const req={method:'POST',headers:{'x-cloudy-pilot-code':env.CLOUDY_PILOT_ACCESS_CODE},body:{area_id:'purnea-public',question:' NDVI? '}};
test('proxy denies unauthorized calls before spending provider budget',async()=>{
  const res=response();
  await proxyReport({...req,headers:{}},res,env,()=>assert.fail('called upstream'));
  assert.equal(res.code,401);
});
test('proxy sends the server token to the fixed backend only',async()=>{
  const res=response();
  await proxyReport(req,res,env,async(url,opts)=>{
    assert.equal(url,'https://ravi8084-deer.hf.space/api/cloudy/ask');
    assert.equal(opts.headers.authorization,'Bearer test-token');
    assert.equal(opts.redirect,'error');
    assert.deepEqual(JSON.parse(opts.body),{area_id:'purnea-public',question:'NDVI?'});
    return Response.json({mode:'live',answer:'OK'});
  });
  assert.equal(res.code,200);
  assert.equal(res.data.answer,'OK');
});
