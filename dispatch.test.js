const test=require('node:test'),assert=require('node:assert/strict'),route=require('./dispatch');
test('reserve',()=>assert.deepEqual(route({id:'A',type:'created'}),['fulfil',{orderId:'A',action:'reserve'}]));
test('release',()=>assert.deepEqual(route('{"id":"B","type":"cancelled"}'),['release',{orderId:'B',action:'release'}]));
test('reject unknown event',()=>assert.throws(()=>route({id:'A',type:'other'})));
test('reject missing ID',()=>assert.throws(()=>route({type:'created'})));
