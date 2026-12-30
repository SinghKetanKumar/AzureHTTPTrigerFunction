const test=require('node:test'),assert=require('node:assert/strict'),run=require('./intake');
test('filters input',async()=>{
  const out=[];
  const response=await run({json:async()=>({id:'42',type:'created',extra:1})},m=>out.push(m));
  assert.equal(response.status,202);
  assert.deepEqual(out,[{id:'42',type:'created'}]);
});
for(const data of ['{','null','{"id":"42","type":"invalid"}','{"id":" ","type":"created"}']){
  test('reject '+data,async()=>assert.equal((await run({json:async()=>JSON.parse(data)},assert.fail)).status,400));
}
