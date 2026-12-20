import assert from 'node:assert/strict';
import test from 'node:test';
import {replyFor} from '../src/evidence.js';

test('NDVI keeps precise sourced values and the single-scene limit',()=>{
  const reply=replyFor('What did Sentinel-2 see?');
  assert.match(reply.body,/0\.313.*100\.0%.*cannot establish a trend/);
  assert.equal(new URL(reply.sources[0].url).hostname,'earth-search.aws.element84.com');
});
test('water and soil keep availability caveats',()=>{
  assert.match(replyFor('Is there flooding?').body,/does not confirm the absence of flooding/);
  assert.deepEqual(replyFor('Soil pH?').sources,[]);
  assert.match(replyFor('Soil pH?').body,/unavailable/);
});
test('weather is dated and never represented as live',()=>{
  const reply=replyFor('Weather advisory?');
  assert.match(reply.body,/neither live weather nor a farm observation/);
  assert.match(reply.sources[0].date,/^2026-12-/);
});

test('brief is sourced and dated and never reuses city evidence for a drawn field',async()=>{
  const {areaBrief,samplePlaces}=await import('../src/evidence.js');
  const purnea=samplePlaces[0], brief=areaBrief(purnea);
  assert.equal(brief.date,'2026-12-17');
  assert.equal(brief.sources.length,2);
  assert.match(brief.facts[0][1],/0\.313.*100\.0%.*cannot establish a trend/);
  assert.match(brief.facts[1][1],/does not rule out flooding/);
  assert.match(brief.facts[3][1],/Not live weather/);
  assert.equal(areaBrief(samplePlaces[1]),null);
  assert.equal(areaBrief({...purnea,field:'My field'}),null);
  assert.equal(areaBrief({...purnea,points:[[1,1],[2,2],[3,3]]}),null);
  assert.equal(areaBrief({...purnea,region:'Elsewhere'}),null);
});
