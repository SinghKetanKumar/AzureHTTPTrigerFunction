module.exports=function route(event){
  if(typeof event==='string') event=JSON.parse(event);
  if(typeof event?.id!=='string'||!/^[A-Za-z0-9_-]{1,64}$/.test(event.id)) throw Error('Invalid ID');
  switch(event.type){
    case 'created':return ['fulfil',{orderId:event.id,action:'reserve'}];
    case 'cancelled':return ['release',{orderId:event.id,action:'release'}];
    default: throw Error('Unknown event');
  }
};
