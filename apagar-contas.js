// Apaga de verdade as contas cujo prazo de 30 dias venceu. Roda pelo GitHub Actions.
const admin=require("firebase-admin"),cloudinary=require("cloudinary").v2;
if(!process.env.CLOUDINARY_URL)throw new Error("Falta o segredo CLOUDINARY_URL");
admin.initializeApp({credential:admin.credential.cert(JSON.parse(process.env.FIREBASE_SERVICE_ACCOUNT))});
const db=admin.firestore();

function acharArquivos(dado,lista){
  const re=/res\.cloudinary\.com\/[^\/]+\/(image|video|raw)\/upload\/([^"\\?\s]+)/g;let m;
  const txt=JSON.stringify(dado||{});
  while((m=re.exec(txt))){
    // tira os ajustes do link (ex.: q_auto:good,w_1080,c_limit/) e a versão (v123/)
    const T=/^(?:(?:q|w|h|c|so|f|e|g|ar|du|eo|fl|br|vc|ac|dpr)_[^,\/]*(?:,|\/))+/;
    let id=m[2].replace(T,"").replace(/^v\d+\//,"");
    if(m[1]!=="raw")id=id.replace(/\.[a-z0-9]+$/i,"");
    lista.set(id,m[1]);
  }
}
const tirarUm=(ref,campo)=>ref.update({[campo]:admin.firestore.FieldValue.increment(-1)});

async function apagarConta(uid){
  const arquivos=new Map();
  const videos=(await db.collection("videos").get()).docs;
  const meus=videos.filter(v=>v.data().autorUid===uid);
  const stories=(await db.collection("stories").where("autorUid","==",uid).get()).docs;
  const conversas=(await db.collection("conversas").where("participantes","array-contains",uid).get()).docs;
  const msgs=[];
  for(const c of conversas){
    for(const m of (await c.ref.collection("msgs").where("de","==",uid).get()).docs){
      msgs.push(m);if(["img","audio"].includes(m.data().tipo))acharArquivos(m.data(),arquivos);
    }
  }
  const perfil=await db.doc("users/"+uid).get();
  [...meus,...stories,perfil].forEach(d=>acharArquivos(d.data(),arquivos));

  // arquivos primeiro: se falhar, tenta de novo amanhã
  for(const [id,tipo] of arquivos){
    const r=await cloudinary.uploader.destroy(id,{resource_type:tipo,invalidate:true});
    if(!["ok","not found"].includes(r.result))throw new Error("Cloudinary: "+r.result);
  }

  for(const v of videos){
    if(v.data().autorUid===uid){await db.recursiveDelete(v.ref);continue}
    for(const [col,campo] of [["curtidas","curtidas"],["salvos","salvamentos"],["compart",null]]){
      const d=v.ref.collection(col).doc(uid);
      if((await d.get()).exists){await d.delete();if(campo)await tirarUm(v.ref,campo)}
    }
    for(const c of (await v.ref.collection("comentarios").where("uid","==",uid).get()).docs){
      await c.ref.delete();await tirarUm(v.ref,"comentarios");
    }
  }
  for(const d of [...stories,...msgs])await d.ref.delete();
  for(const c of conversas)await c.ref.set({ultima:"🚫 Mensagem apagada",nomes:{[uid]:"Conta excluída"},fotos:{[uid]:""}},{merge:true});
  for(const campo of ["seguidor","seguido"])
    for(const d of (await db.collection("seguidores").where(campo,"==",uid).get()).docs)await d.ref.delete();
  await db.recursiveDelete(db.doc("users/"+uid));
  for(const col of ["carteira","dados","fcm"])await db.doc(col+"/"+uid).delete();
  try{await admin.auth().deleteUser(uid)}catch(e){if(e.code!=="auth/user-not-found")throw e}
  await db.doc("excluindo/"+uid).delete();
}

(async()=>{
  const vencidas=(await db.collection("excluindo").where("excluirEm","<=",Date.now()).get()).docs;
  let erros=0;
  for(const d of vencidas){
    try{await apagarConta(d.id)}catch(e){erros++;console.log("Falha em uma conta:",e.code||e.message)}
  }
  console.log("Vencidas:",vencidas.length,"Falhas:",erros);
  if(erros)process.exit(1);
})();
