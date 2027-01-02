// Copia os vídeos do Cloudinary para o R2 e troca o link no Firestore. Não apaga nada.
const { initializeApp, cert } = require("firebase-admin/app");
const { getFirestore } = require("firebase-admin/firestore");

const R2 = "https://vidios.vandersoncruzmonteiro4.workers.dev";
const { FIREBASE_SERVICE_ACCOUNT: conta, MIGRAR: senha, LIMITE = "1" } = process.env;
if (!conta || !senha) throw new Error("Faltam os segredos FIREBASE_SERVICE_ACCOUNT ou MIGRAR");
initializeApp({ credential: cert(JSON.parse(conta)) });

(async () => {
  const todos = (await getFirestore().collection("videos").get()).docs;
  const antigos = todos.filter(d => String(d.data().url || "").startsWith("https://res.cloudinary.com/"));
  console.log("Faltam copiar:", antigos.length);
  const max = Number(LIMITE) || antigos.length; // 0 = todos
  let certos = 0, erros = 0;
  for (const doc of antigos.slice(0, max)) {
    const { url, autorUid } = doc.data();
    try {
      const origem = await fetch(url);
      if (!origem.ok) throw new Error("Cloudinary " + origem.status);
      const video = Buffer.from(await origem.arrayBuffer());
      const chave = "v/" + autorUid + "/" + doc.id + ".mp4";
      const envio = await fetch(R2 + "/migrar/" + chave, { method: "PUT", headers: { "x-migrar": senha }, body: video });
      if (!envio.ok || (await envio.text()) !== "ok") throw new Error("Worker " + envio.status);
      const confere = await fetch(R2 + "/" + chave, { method: "HEAD" });
      if (Number(confere.headers.get("content-length")) !== video.length) throw new Error("o arquivo não chegou inteiro");
      await doc.ref.update({ url: R2 + "/" + chave, path: chave, urlAntiga: url });
      certos++;
      console.log("OK", doc.id);
    } catch (e) {
      erros++;
      console.log("ERRO", doc.id, e.message);
    }
  }
  console.log("Copiados:", certos, "Com erro:", erros);
  if (erros) process.exitCode = 1;
})();
