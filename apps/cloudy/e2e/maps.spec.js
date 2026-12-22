/* global window, document, HTMLElement, customElements */
import {expect,test} from '@playwright/test';

// Run against a build with VITE_GOOGLE_MAPS_API_KEY=fixture-map-key.
// This in-browser fixture verifies the real React/SDK integration without making
// provider calls or charging a Maps account. A separate restricted-key smoke
// test checks Google itself.
test.skip(!process.env.CLOUDY_MAP_FIXTURE,'Run the explicit Google Maps fixture suite.');

async function installMapFixture(page,deny=false){
  await page.addInitScript(({deny})=>{
    class FixtureMap {
      constructor(node,options){
        this.node=node;this.options=options;this.handlers={};
        const status=document.createElement('div');status.className='gm-style';
        status.textContent='Map fixture';node.append(status);
        const click=document.createElement('button');click.type='button';click.textContent='First corner';
        click.addEventListener('click',()=>this.handlers.click?.({latLng:{toJSON:()=>({lat:25.76,lng:87.47})}}));
        const click2=document.createElement('button');click2.type='button';click2.textContent='Second corner';
        click2.addEventListener('click',()=>this.handlers.click?.({latLng:{toJSON:()=>({lat:25.77,lng:87.48})}}));
        node.append(click,click2);
        setTimeout(()=>deny?window.gm_authFailure?.():this.handlers.tilesloaded?.(),25);
      }
      addListener(type,fn){this.handlers[type]=fn;return {remove:()=>delete this.handlers[type]};}
      fitBounds(bounds){this.node.dataset.fit=JSON.stringify(bounds);}
      setCenter(center){this.node.dataset.center=JSON.stringify(center);}
      setZoom(){}
    }
    class FixtureRectangle {setOptions(){} setVisible(){} setMap(){}}
    class FixturePlace extends HTMLElement {
      connectedCallback(){
        const input=document.createElement('input');input.setAttribute('aria-label','Search fixture place');
        const select=document.createElement('button');select.type='button';select.textContent='Bekwai, Ghana';
        select.addEventListener('click',()=>{
          const event=new Event('gmp-select');
          Object.defineProperty(event,'placePrediction',{value:{text:{toString:()=> 'Bekwai, Ghana'},toPlace:()=>({
            fetchFields:async()=>{},location:{toJSON:()=>({lat:6.45,lng:-1.57})},
            viewport:{north:6.48,south:6.4,east:-1.5,west:-1.6}
          })}});
          this.dispatchEvent(event);
        });
        this.append(input,select);
      }
    }
    customElements.define('fixture-place',FixturePlace);
    window.google={maps:{importLibrary:async name=>name==='maps'?{Map:FixtureMap,Rectangle:FixtureRectangle}:{PlaceAutocompleteElement:FixturePlace}}};
  },{deny});
}
test('live-map UI navigates Bekwai without borrowing Purnea report; pilot remains explicit',async({page})=>{
  await installMapFixture(page);
  let calls=0;
  await page.route('**/api/cloudy/ask',r=>{calls++;return r.fulfill({json:{mode:'live',answer:'Purnea fixture',scope:'Public Purnea box'}});});
  await page.goto('/');
  await expect(page.locator('.google-map-canvas')).toHaveCount(0);
  await page.getByRole('button',{name:'Change the area for this chat'}).click();
  await page.getByRole('button',{name:'Bekwai, Ghana'}).click();
  await expect(page.locator('.google-map-canvas')).toHaveAttribute('data-fit',/6\.48/);
  await page.getByRole('button',{name:'Use this area'}).click();
  await page.getByRole('textbox',{name:'Message Earth'}).fill('NDVI?');
  await page.getByRole('button',{name:'Send message'}).click();
  await expect(page.getByText('Live reports aren’t available for Bekwai, Ghana',{exact:false})).toBeVisible();
  expect(calls).toBe(0);
  const saved=await page.evaluate(()=>localStorage.getItem('earth-prototype-v2'));
  expect(saved).not.toContain('Google Maps search');
  await page.getByRole('button',{name:'Change the area for this chat'}).click();
  await page.getByRole('button',{name:'Public Purnea test area'}).click();
  await expect(page.locator('.google-map-canvas')).toHaveAttribute('data-fit',/87\.46168/);
  await page.getByRole('button',{name:'Use this area'}).click();
  await page.getByRole('textbox',{name:'Message Earth'}).fill('NDVI?');
  await page.getByRole('button',{name:'Send message'}).click();
  await expect(page.getByText('Purnea fixture')).toBeVisible();
  expect(calls).toBe(1);
});
test('map authentication failure shows explicit illustrative fallback',async({page})=>{
  await installMapFixture(page,true);
  await page.goto('/');
  await page.getByRole('button',{name:'Change the area for this chat'}).click();
  await expect(page.getByRole('alert')).toContainText('Google Maps unavailable');
  await page.getByRole('button',{name:'Open example map'}).click();
  await expect(page.getByText('Illustrative map',{exact:true})).toBeVisible();
});

test('rectangle selection is scoped to this tab and never sends a report',async({page})=>{
  await installMapFixture(page);
  let calls=0;
  await page.route('**/api/cloudy/ask',r=>{calls++;return r.abort();});
  await page.goto('/');
  await page.getByRole('button',{name:'Change the area for this chat'}).click();
  await page.getByRole('button',{name:'Select area',exact:true}).click();
  await expect(page.getByRole('button',{name:'Use rectangle'})).toBeDisabled();
  await page.getByRole('button',{name:'First corner'}).click();
  await page.getByRole('button',{name:'Second corner'}).click();
  await page.getByRole('button',{name:'Use rectangle'}).click();
  await expect(page.getByRole('button',{name:'Change the area for this chat'})).toContainText('My area');
  await page.getByRole('textbox',{name:'Message Earth'}).fill('NDVI?');
  await page.getByRole('button',{name:'Send message'}).click();
  await expect(page.getByText('The selected boundary is not connected to live measurements yet.')).toBeVisible();
  expect(calls).toBe(0);
  expect(await page.evaluate(()=>localStorage.getItem('earth-prototype-v2'))).not.toContain('geoBounds');
});
