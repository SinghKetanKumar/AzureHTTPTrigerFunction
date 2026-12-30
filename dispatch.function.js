const {app,output}=require('@azure/functions');
const route=require('./dispatch');
const bindings=new Map(['fulfil','release'].map(queueName=>[queueName,
  output.serviceBusQueue({queueName,connection:'ServiceBus'})]));
app.serviceBusQueue('dispatch',{queueName:'events',connection:'ServiceBus',
  extraOutputs:[...bindings.values()],handler:async(msg,ctx)=>{
    const [name,command]=route(msg);
    ctx.extraOutputs.set(bindings.get(name),command);
  }});
