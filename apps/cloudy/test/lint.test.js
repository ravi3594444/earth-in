import {test} from 'node:test';
import assert from 'node:assert/strict';
import {ESLint} from 'eslint';

test('frontend lint rejects both native prompt patterns',async()=>{
  const lint=new ESLint();
  for(const text of ['window.prompt("code");','prompt("code");']){
    const [result]=await lint.lintText(text,{filePath:'src/blocked-prompt.js'});
    assert.ok(result.messages.some(m=>m.severity===2&&m.message.includes('in-app dialog')));
  }
});
