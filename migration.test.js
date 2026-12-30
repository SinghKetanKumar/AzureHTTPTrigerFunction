const test=require('node:test'), assert=require('node:assert/strict');
const {names,convert,build}=require('./migrate');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const load=n=>structuredClone(require('./'+n+'.consumption.json'));
for(const n of names){
 test(n+' preserves the definition and matches the checked-in target',()=>{
  const source=load(n), target=convert(source);
  assert.deepEqual(target,require('./'+n+'.standard.json'));
  assert.deepEqual(target.definition,source.properties.definition);
  assert.equal(target.kind,'Stateful');
 });
}
for(const [label,change,err] of [
 ['connector',d=>d.actions.Prepare_command.type='ApiConnection',/Unsupported/],
 ['cycle',d=>d.actions.Prepare_command.runAfter={Reply:['Succeeded']},/Cyclic/],
 ['missing action',d=>d.actions.Reply.runAfter={unknown:['Succeeded']},/Invalid dependency/],
 ['parameters',d=>d.parameters.secret={type:'SecureString'},/parameters/],
 ['other trigger',d=>d.triggers.Receive.type='Recurrence',/HTTP/]
]){
 test('rejects '+label,()=>{const src=load(names[0]);change(src.properties.definition);assert.throws(()=>convert(src),err)});
}
test('both independent outputs must finish before the fan-out response',()=>{
 const a=convert(load(names[1])).definition.actions;
 assert.deepEqual(a.Prepare_command.runAfter,{});
 assert.deepEqual(a.Prepare_audit.runAfter,{});
 assert.deepEqual(a.Reply.runAfter,{Prepare_command:['Succeeded'],Prepare_audit:['Succeeded']});
});
test('build produces two workflow directories and a separate Standard host',t=>{
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),'workflow-lab-'));
 t.after(()=>fs.rmSync(dir,{recursive:true,force:true}));
 build(dir);
 for(const n of names)assert.deepEqual(require(path.join(dir,n,'workflow.json')),require('./'+n+'.standard.json'));
 assert.match(require(path.join(dir,'host.json')).extensionBundle.id,/Workflows$/);
});
