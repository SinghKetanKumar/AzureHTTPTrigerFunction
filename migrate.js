// Deliberately narrow adapter for the two connector-free examples in this repo.
const fs = require('node:fs');
const path = require('node:path');
const names = ['order-routing', 'dispatch-fanout'];
function convert(resource) {
  if(resource?.type !== 'Microsoft.Logic/workflows') throw Error('Expected a Consumption workflow');
  const d=resource.properties.definition;
  if(Object.keys(resource.properties).some(k=>k!=='definition') || Object.keys(d.parameters||{}).length)
    throw Error('Review parameters, connections and resource settings manually');
  const triggers=Object.values(d.triggers);
  if(triggers.length!==1 || triggers[0].type!=='Request' || triggers[0].kind!=='Http')
    throw Error('Only a single HTTP request is supported');
  const actions=Object.entries(d.actions);
  if(actions.filter(([,a])=>a.type==='Response').length!==1) throw Error('Expected one response');
  const pending=new Set(Object.keys(d.actions));
  for(const [id,a] of actions){
    if(!['Compose','Response'].includes(a.type)) throw Error('Unsupported action '+id);
    for(const [key,status] of Object.entries(a.runAfter||{})){
      if(!Object.hasOwn(d.actions,key)||status.length!==1||status[0]!=='Succeeded')
        throw Error('Invalid dependency in '+id);
    }
  }
  while(pending.size){
    const before=pending.size;
    for(const key of pending){
      if(Object.keys(d.actions[key].runAfter||{}).every(k=>!pending.has(k)))pending.delete(key);
    }
    if(pending.size===before)throw Error('Cyclic dependencies');
  }
  return {definition:structuredClone(d),kind:'Stateful'};
}
function build(dir){
  const write=(name,x)=>{
    const file=path.join(dir,name);
    fs.mkdirSync(path.dirname(file),{recursive:true});
    fs.writeFileSync(file,JSON.stringify(x,null,2)+'\n');
  };
  const converted=names.map(n=>[n,convert(require('./'+n+'.consumption.json'))]);
  for(const [n,x] of converted) write(n+'/workflow.json',x);
  write('host.json',{version:'2.0',extensionBundle:{id:'Microsoft.Azure.Functions.ExtensionBundle.Workflows',version:'[1.*, 2.0.0)'}});
  write('connections.json',{managedApiConnections:{},serviceProviderConnections:{}});
}
if(require.main===module)build(path.join(__dirname,'build','standard'));
module.exports={convert,build,names};
