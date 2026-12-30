module.exports = async function intake(req, output) {
  const event = await req.json().catch(() => null);
  if (typeof event?.id !== 'string' || !/^[A-Za-z0-9_-]{1,64}$/.test(event.id)
      || !['created','cancelled'].includes(event.type)) {
    return {status:400,jsonBody:{error:'Supply an alphanumeric id and created or cancelled type'}};
  }
  output({id:event.id,type:event.type});
  return {status:202,jsonBody:{accepted:event.id}};
};
