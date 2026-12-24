import {expect,test} from '@playwright/test';

test('cancel restores draft; bad code stays in dialog; valid code returns evidence',async({page})=>{
  const calls=[];
  await page.route('**/api/cloudy/ask',async route=>{
    const code=route.request().headers()['x-cloudy-pilot-code'];
    calls.push(code);
    await route.fulfill(code==='fixture-code'?{json:{
      mode:'live',answer:'Measured fixture response.',scope:'Public Purnea box',
      evidence:[{name:'Sentinel-2 NDVI',url:'https://example.com/evidence',date:'2026-12-17',note:'Test data'}],
    }}:{status:401,json:{detail:'Pilot code required.'}});
  });
  await page.goto('/');
  const composer=page.getByRole('textbox',{name:'Message Earth'});
  const send=page.getByRole('button',{name:'Send message'});
  await expect(send).toBeDisabled();
  await composer.fill('What did Sentinel-2 see?');
  await composer.press('Enter');
  const dialog=page.getByRole('dialog',{name:'Cloudy pilot access'});
  await expect(dialog).toBeVisible();
  await dialog.getByRole('button',{name:'Cancel'}).click();
  await expect(dialog).toHaveCount(0);
  await expect(composer).toBeFocused();
  await expect(composer).toHaveValue('What did Sentinel-2 see?');
  await expect(page.getByText('Report failed')).toHaveCount(0);
  await send.click();
  await expect(dialog).toBeVisible();
  const code=dialog.getByLabel('Pilot access code');
  const next=dialog.getByRole('button',{name:'Continue'});
  await code.fill('wrong');
  await next.click();
  await expect(dialog.getByRole('alert')).toContainText('That code didn’t work');
  await code.fill('fixture-code');
  await code.press('Enter');
  await expect(page.getByText('Measured fixture response.')).toBeVisible();
  await expect(dialog).toHaveCount(0);
  await page.getByText('View evidence').click();
  await expect(page.getByRole('link',{name:'Sentinel-2 NDVI'})).toBeVisible();
  expect(calls).toEqual([undefined,undefined,'wrong','fixture-code']);
});

test('Bekwai gets a city message without an API call',async({page})=>{
  let calls=0;
  await page.route('**/api/cloudy/ask',route=>{calls+=1;return route.abort();});
  await page.goto('/');
  await page.getByRole('button',{name:'Change the area for this chat'}).click();
  await page.getByRole('textbox',{name:'Search a city or area'}).fill('Bekwai');
  await page.getByRole('button',{name:'Bekwai, Ghana'}).click();
  await page.getByRole('button',{name:'Use this area'}).click();
  await page.getByRole('textbox',{name:'Message Earth'}).fill('What did Sentinel-2 see?');
  await page.getByRole('button',{name:'Send message'}).click();
  await expect(page.getByText('Live reports aren’t available for Bekwai',{exact:false})).toBeVisible();
  expect(calls).toBe(0);
});

test('keyboard focus stays rounded and a failed report retries without demo data',async({page})=>{
  let calls=0;
  await page.route('**/api/cloudy/ask',route=>{
    calls+=1;
    return route.fulfill(calls===1?{status:502,json:{detail:'Backend unavailable.'}}:{
      json:{mode:'live',answer:'Report recovered.',scope:'Public Purnea box'},
    });
  });
  await page.goto('/');
  const composer=page.getByRole('textbox',{name:'Message Earth'});
  await page.getByRole('button',{name:/Try:/}).press('Tab');
  await expect(composer).toBeFocused();
  const focus=await composer.evaluate(input=>{
    const view=input.ownerDocument.defaultView;
    const shell=view.getComputedStyle(input.form);
    return {field:view.getComputedStyle(input).outlineStyle,shell:shell.outlineStyle,radius:shell.borderRadius};
  });
  expect(focus.field).toBe('none');
  expect(focus.shell).toBe('solid');
  expect(parseFloat(focus.radius)).toBeGreaterThan(0);
  await composer.fill('NDVI?');
  await composer.press('Enter');
  await expect(page.getByText('Backend unavailable.')).toBeVisible();
  await expect(page.getByText('Report failed · no sample shown')).toBeVisible();
  await page.getByRole('button',{name:/Retry report for Purnea/}).click();
  await expect(page.getByText('Report recovered.')).toBeVisible();
  expect(calls).toBe(2);
});
