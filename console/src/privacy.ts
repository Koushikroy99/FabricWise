// Defense in depth for local drafts. The Python adapter remains authoritative.
const secretKey=/(?:^|_)(?:password|passwd|passphrase|credentials?|secret|api_key|apikey|access_token|refresh_token|auth_token|private_key|client_secret|authorization|cookie|session_token)(?:$|_)/;
const secretValue=/-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[A-Z0-9]{16}|ASIA[A-Z0-9]{16}|xox[baprs]-[A-Za-z0-9-]{10,})\b|\bBearer\s+[A-Za-z0-9._~+/=-]{12,}|\b[a-z][a-z0-9+.-]*:\/\/[^\s/@:]+:[^\s/@]+@|\b(?:password|passwd|api[_ -]?key|client[_ -]?secret|access[_ -]?token)\s*[:=]\s*[^\s,;]{4,}/i;
export function assertPrivateInput(data:unknown){
 const stack=[data];let inspected=0;
 const fail=()=>{throw Error('Possible credential material. Remove secrets before importing or exporting.')};
 while(stack.length){
  const v=stack.pop();if(++inspected>500000)throw Error('Document exceeds privacy inspection limit.');
  if(typeof v==='string'){if(secretValue.test(v))fail()}
  else if(Array.isArray(v)){for(const item of v)stack.push(item)}
  else if(v&&typeof v==='object')for(const [k,child] of Object.entries(v)){
   const n=k.replace(/([a-z0-9])([A-Z])/g,'$1_$2').toLowerCase().replace(/[^a-z0-9]+/g,'_');
   if(secretValue.test(k)||(secretKey.test(n)&&child!==null&&child!==''&&child!==false))fail();
   stack.push(child)
  }
 }
}
