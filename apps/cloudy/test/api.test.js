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
