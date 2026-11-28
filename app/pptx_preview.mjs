import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const [lib,file,out,chosen]=process.argv.slice(2);
const {PresentationFile,FileBlob}=await import(pathToFileURL(lib).href);
const deck=await PresentationFile.importPptx(await FileBlob.load(file));
await fs.mkdir(out,{recursive:true});
for(const [i,slide] of deck.slides.items.entries()) {
 if(chosen && i+1!==Number(chosen))continue;
 const png=await deck.export({slide,format:'png',scale:1});
 await fs.writeFile(path.join(out,`page-${String(i+1).padStart(4,'0')}.png`),new Uint8Array(await png.arrayBuffer()));
}
