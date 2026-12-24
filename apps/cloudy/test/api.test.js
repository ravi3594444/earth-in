import {test} from 'node:test';
import assert from 'node:assert/strict';
import {askCloudy} from '../src/api.js';
test('same-origin staging response carries its evidence and mode', async()=>{
  const fetcher=async (url,opts)=>{
    assert.equal(url,'/api/cloudy/ask');
    assert.deepEqual(JSON.parse(opts.body),{area_id:'purnea-public',question:'NDVI?'});
    return Response.json({answer:'A measured value',mode:'live',scope:'Purnea public area',evidence:[{name:'Sentinel-2 NDVI'}]});
  };
  const report=await askCloudy('NDVI?',fetcher);
  assert.match(report.note,/Live source lookup/);
  assert.equal(report.sources[0].name,'Sentinel-2 NDVI');
});
test('bad or unavailable response does not silently fall back',async()=>{
  await assert.rejects(askCloudy('NDVI?',async()=>Response.json({detail:'No usable satellite evidence'}, {status:503})),/No usable satellite evidence/);
  await assert.rejects(askCloudy('NDVI?',async()=>Response.json({answer:'unknown mode',mode:'surprise'})),/No sample was substituted/);
});
test('401 is returned to the UI without a silent retry or a report',async()=>{
  let calls=0;
  await assert.rejects(askCloudy('NDVI?',async()=>{
    calls+=1;
    return Response.json({detail:'A valid Cloudy pilot access code is required.'},{status:401});
  }),{status:401});
  assert.equal(calls,1);
});
test('a pilot code goes only in the same-origin header', async()=>{
  await askCloudy('NDVI?',async(url,opts)=>{
    assert.equal(url,'/api/cloudy/ask');
    assert.equal(opts.headers['X-Cloudy-Pilot-Code'],'fake-test-code');
    assert.equal(opts.body.includes('fake-test-code'),false);
    return Response.json({answer:'Evidence',mode:'live'});
  },{pilotCode:'fake-test-code'});
});
