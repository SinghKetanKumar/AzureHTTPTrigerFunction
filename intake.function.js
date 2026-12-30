const {app,output}=require('@azure/functions');
const intake=require('./intake');
const queue=output.serviceBusQueue({queueName:'events',connection:'ServiceBus'});
app.http('events',{methods:['POST'],authLevel:'function',extraOutputs:[queue],
  handler:(req,ctx)=>intake(req,msg=>ctx.extraOutputs.set(queue,msg))});
