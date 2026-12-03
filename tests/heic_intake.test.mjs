import assert from 'node:assert/strict';
import test from 'node:test';
import { decodeHeicImage, isHeicHeader } from '../public/assets/heic-intake.mjs';

const ascii = new TextEncoder();
function box(major='heic', compatibles=['mif1','heic']) {
  const bytes = new Uint8Array(16 + compatibles.length * 4);
  new DataView(bytes.buffer).setUint32(0, bytes.length);
  bytes.set(ascii.encode('ftyp'+major), 4);
  for (const [i, brand] of compatibles.entries()) bytes.set(ascii.encode(brand), 16+i*4);
  return bytes;
}
const file = (bytes=box(),type='image/heic') => new Blob([bytes],{type});

test('recognizes HEVC still-photo brands in a well-bounded ftyp box', () => {
  assert(isHeicHeader(box()));
  assert(isHeicHeader(box('mif1',['heix'])));
  assert(!isHeicHeader(box('mif1',[])));
  assert(!isHeicHeader(box('avif',['mif1','avif'])));
  assert(!isHeicHeader(box('msf1',['heic','hevc'])));
  assert(!isHeicHeader(box('heic',['heic','avif'])));
  assert(!isHeicHeader(box().subarray(0,19)));
  const crooked = box();
  new DataView(crooked.buffer).setUint32(0, crooked.length - 1);
  assert(!isHeicHeader(crooked));
});

function mockBrowser(t,{width=4000,height=2000,failure=false,wait=false}={}) {
  const calls = [];
  t.mock.method(URL,'createObjectURL',blob=>{ calls.push(['object-url',blob.type]); return 'blob:local-image'; });
  t.mock.method(URL,'revokeObjectURL',url=>calls.push(['revoke',url]));
  t.mock.method(globalThis,'fetch',()=>{ throw Error('No network requests permitted'); });
  const canvas = {getContext:()=>({
    fillStyle:'',fillRect:(...args)=>calls.push(['fill',...args]),
    drawImage:(image,...args)=>calls.push(['draw',image.src,...args])
  })};
  Object.defineProperty(globalThis,'document',{configurable:true,value:{createElement:()=>canvas}});
  Object.defineProperty(globalThis,'Image',{configurable:true,value:class {
    naturalWidth = width; naturalHeight = height;
    async decode() {
      calls.push(['decode',this.src]);
      if (wait) return new Promise(()=>{});
      if (failure) throw new Error('native decoder unavailable');
    }
  }});
  t.after(()=>{ delete globalThis.Image; delete globalThis.document; });
  return {calls,canvas};
}

test('normalizes generic MIME; only local decoded pixels enter a bounded canvas', async t => {
  const {canvas,calls}=mockBrowser(t);
  assert.equal(await decodeHeicImage(file(box(),'application/octet-stream')),canvas);
  assert.deepEqual([canvas.width,canvas.height],[1600,800]);
  assert.deepEqual(calls,[
    ['object-url','image/heic'],['decode','blob:local-image'],['fill',0,0,1600,800],
    ['draw','blob:local-image',0,0,1600,800],['revoke','blob:local-image']
  ]);
});
test('rejects invalid bytes, MIME mismatches and oversized files before decoding', async t => {
  const {calls}=mockBrowser(t);
  await assert.rejects(decodeHeicImage(file(box('avif',['avif']))),/supported HEIC/);
  await assert.rejects(decodeHeicImage(file(box(),'image/jpeg')),/file type/);
  await assert.rejects(decodeHeicImage(new Blob([new Uint8Array(8000001)])),/8 MB/);
  assert.deepEqual(calls,[]);
});
test('cleanly declines unsupported native decoders and releases original bytes', async t => {
  const {calls}=mockBrowser(t,{failure:true});
  await assert.rejects(decodeHeicImage(file()),/this browser.*JPEG or PNG/);
  assert.deepEqual(calls.at(-1),['revoke','blob:local-image']);
});
test('rejects oversized decoded dimensions without painting', async t => {
  const {calls}=mockBrowser(t,{width:50000,height:5000});
  await assert.rejects(decodeHeicImage(file()),/smaller/);
  assert(!calls.some(([name])=>name==='draw'));
  assert.equal(calls.at(-1)[0],'revoke');
});
test('aborting a decode releases the object URL and does not paint stale pixels', async t => {
  const {calls}=mockBrowser(t,{wait:true});
  const abort=new AbortController();
  const attempted=decodeHeicImage(file(),abort.signal);
  setTimeout(()=>abort.abort(),10);
  await assert.rejects(attempted,{name:'AbortError'});
  assert.deepEqual(calls,[['object-url','image/heic'],['decode','blob:local-image'],['revoke','blob:local-image']]);
});
