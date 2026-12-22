import test from 'node:test';
import assert from 'node:assert/strict';
import {rectangleBounds,validPoint,persistedAreas} from '../src/map-selection.js';
import {hasSavedEvidence,samplePlaces} from '../src/evidence.js';

test('coordinate rectangle is ordered and constrained',()=>{
  assert.deepEqual(rectangleBounds({lat:25.8,lng:87.5},{lat:25.7,lng:87.4}),{west:87.4,south:25.7,east:87.5,north:25.8});
  assert.equal(rectangleBounds({lat:25,lng:87},{lat:25,lng:87}),null);
  assert.equal(rectangleBounds({lat:25,lng:87},{lat:25.5,lng:87.1}),null);
  assert.equal(rectangleBounds({lat:25,lng:-179.9},{lat:25.1,lng:179.9}),null);
  assert.equal(validPoint({lat:NaN,lng:0}),false);
});
test('Google place names never grant access to the fixed Purnea report',()=>{
  const area={...samplePlaces[0],mapSource:'google',center:{lat:25.7,lng:87.5}};
  assert.equal(hasSavedEvidence(area),false);
  assert.equal(hasSavedEvidence({...samplePlaces[0],geoBounds:{west:1,east:2,south:3,north:4}}),false);
  assert.equal(hasSavedEvidence(samplePlaces[0]),true);
  assert.deepEqual(persistedAreas({area,saved:[area,samplePlaces[0]]},samplePlaces),{area:samplePlaces[0],saved:[samplePlaces[0]]});
});
