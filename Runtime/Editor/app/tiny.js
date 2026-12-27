self.onmessage=async ({data:{mono,lang}})=>{
 try{
 const source=new URL('./vendor/',location.href);
 const original=self.fetch.bind(self);
 self.fetch=async(q,opts)=>{
  let u=typeof q==='string'?q:q.url||String(q);
  if(u.startsWith('blob:'))return original(q,opts);
  if(u.startsWith('https://huggingface.co/')||u.startsWith(source.href)){
   let name=u.split('?')[0].split('/').pop();
   if(!/^[a-z0-9_.-]+$/i.test(name))throw Error('资源名无效');
   return original(new URL(name,source),opts)
  }
  throw Error('此模式只加载本机资源')
 };
 const {pipeline,env}=await import(new URL('transformers.min.js',source));
 env.allowLocalModels=false;env.useBrowserCache=false;
 env.backends.onnx.wasm.wasmPaths={mjs:new URL('ort-wasm-simd-threaded.jsep.mjs',source).href,wasm:new URL('ort-wasm-simd-threaded.jsep.wasm',source).href};
 env.backends.onnx.wasm.numThreads=1;
 const pipe=await pipeline('automatic-speech-recognition','Xenova/whisper-tiny',{device:'wasm',dtype:'q8'});
 postMessage({message:'Whisper Tiny 正在本机识别…'});
 const r=await pipe(mono,{language:lang,return_timestamps:true,chunk_length_s:28,stride_length_s:4,task:'transcribe'});
 postMessage({lines:(r.chunks||[]).filter(c=>Number.isFinite(c.timestamp?.[0])&&c.text.trim()).map(c=>({start:c.timestamp[0],end:c.timestamp[1]??mono.length/16000,text:c.text.trim()}))})
 }catch(e){postMessage({error:'内置识别失败 · '+e.message})}
}
