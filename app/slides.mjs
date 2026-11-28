import fs from "node:fs/promises";
import path from "node:path";
import {pathToFileURL} from "node:url";

const [library, directory] = process.argv.slice(2);
const {Presentation, PresentationFile} = await import(pathToFileURL(library).href);
const read = name => fs.readFile(path.join(directory, name), "utf8");
const lesson = JSON.parse(await read("根拠.json"));
const deck = Presentation.create({slideSize:{width:1280,height:720}});
const index = [];

function lines(value, width) {
  const result = [];
  for (const paragraph of value.split("\n")) {
    let line = "", size = 0;
    // Keep NC words, decimal values and Latin units together at a wrap.
    for (const token of paragraph.match(/[A-Za-z0-9]+(?:[.／/⁻−-][A-Za-z0-9¹]+)*|./gu) || []) {
      const w = [...token].reduce((sum,ch)=>sum+(/[ -~]/.test(ch)?0.64:1),0);
      if (line && size+w>width && !/^[。、，）］]/u.test(token)) { result.push(line); line=""; size=0; }
      line+=token; size+=w;
    }
    result.push(line);
  }
  return result;
}
function text(slide, value, x, y, w, h, size, color, bold=false) {
  const shape=slide.shapes.add({geometry:"textbox",position:{left:x,top:y,width:w,height:h},
    fill:"none",line:{fill:"none",width:0}});
  shape.text=value;
  shape.text.style={typeface:"Meiryo",fontSize:size,bold,color,verticalAlignment:"middle",
    insets:{top:0,bottom:0,left:0,right:0},wrap:"none"};
}
function frame(page, n) {
  const slide=deck.slides.add();
  slide.background.fill="#FFFFFF";
  slide.shapes.add({geometry:"rect",position:{left:0,top:0,width:1280,height:112},fill:"#20527A",line:{fill:"none",width:0}});
  const label=(lesson.final ? "" : "下書き　")+page.kind;
  text(slide,label,40,12,1190,27,18,"#FFFFFF");
  const titleLines=lines(page.title,33);
  if(titleLines.length>2) throw Error("見出しが長いため短くしてください："+page.title);
  titleLines.forEach((line,i)=>text(slide,line,40,42+34*i,1200,36,30,"#FFFFFF",true));
  const first=page.refs[0];
  const clock=t=>new Date(t*1000).toISOString().slice(11,19);
  const name=lines(lesson.title,23)[0];
  const source=first.start==null ? "発話ID "+first.id+"（時刻なし）" : clock(first.start)+"〜"+clock(first.end);
  const origin=first.source ? lines(first.source.replace(/\.[^.]+$/,""),22)[0]+"　" : "";
  text(slide,name+"　｜　根拠 "+origin+source+(page.refs.length>1?" ほか":""),
    64,655,1080,35,18,"#60717E");
  text(slide,String(index.length+1),1160,655,60,35,20,"#286483",true);
  index.push({slide:index.length+1,page:n,refs:page.refs.map(v=>v.id)});
  return slide;
}
for (const [n,p] of lesson.pages.entries()) {
  const content=[p.body,...p.flags.map(v=>/^(要確認|補足)/u.test(v)?v:"要確認　"+v)].filter(Boolean).join("\n");
  if(p.image && content && !p.rows.length) {
    const paragraphs=[], overflow=[];
    for(const block of content.split("\n").filter(Boolean)) {
      const wrapped=lines(block,17);
      if(!overflow.length && paragraphs.length+wrapped.length<=12) paragraphs.push(...wrapped);
      else overflow.push(block);
    }
    const slide=frame(p,n);
    slide.images.add({blob:new Uint8Array(await fs.readFile(p.image.file)),contentType:"image/png",
      fit:"contain",alt:p.image.purpose,position:{left:40,top:140,width:760,height:455}});
    slide.shapes.add({geometry:"rect",position:{left:830,top:140,width:410,height:462},fill:"#F1F6FA",line:{fill:"none",width:0}});
    text(slide,"図の説明",850,154,370,30,23,"#20527A",true);
    paragraphs.forEach((v,j)=>text(slide,v,850,201+j*32,370,31,21,"#253443"));
    text(slide,p.image.caption,40,610,760,26,17,"#286483");
    // Preserve long explanations without squeezing text or discarding evidence.
    const remaining=lines(overflow.join("\n"),38);
    if(overflow.length) for(let i=0;i<remaining.length;i+=8) {
      const continued=frame({...p,title:p.title+"（説明・確認の続き）"},n);
      remaining.slice(i,i+8).forEach((v,j)=>text(continued,v,70,160+j*50,1140,46,28,"#253443"));
    }
    continue;
  }
  if(content) {
    const bodyLines=lines(content,38);
    for(let i=0;i<bodyLines.length;i+=8) {
      const slide=frame(p,n);
      bodyLines.slice(i,i+8).forEach((v,j)=>text(slide,v,70,200+j*50,1140,46,28,"#253443"));
    }
  }
  // Split long definitions over rows and pages, without shrinking the type.
  const rows=[];
  for(const [term,meaning] of p.rows) {
    const left=lines(term,12), right=lines(meaning,31);
    for(let i=0;i<Math.max(left.length,right.length);i+=2) {
      rows.push([left.slice(i,i+2).join("\n"),right.slice(i,i+2).join("\n")]);
    }
  }
  for(let i=0;i<rows.length;i+=4) {
    const slide=frame(p,n);
    const values=[["用語","意味・使われ方"],...rows.slice(i,i+4)];
    const table=slide.tables.add({rows:values.length,columns:2,left:64,top:190,width:1152,
      height:values.length*83,columnWidths:[330,822],values});
    for(let r=0;r<values.length;r++) for(let c=0;c<2;c++) {
      const cell=table.getCell(r,c);
      cell.fill=r===0?"#286483":r%2?"#EFF5F8":"#FFFFFF";
      cell.text.style={typeface:"Meiryo",fontSize:24,color:r===0?"#FFFFFF":"#18354D",bold:r===0};
    }
  }
  if(p.image) {
    const slide=frame(p,n);
    slide.images.add({blob:new Uint8Array(await fs.readFile(p.image.file)),contentType:"image/png",
      fit:"contain",alt:p.image.purpose,position:{left:70,top:180,width:1140,height:382}});
    const description=lines(p.image.purpose,54);
    if(description.length>2) throw Error("画像の説明目的を短くしてください："+p.title);
    text(slide,description.join("\n"),70,565,1110,55,20,"#253443");
    text(slide,p.image.caption,70,623,1140,26,18,"#286483");
  }
}
for (const [i,slide] of deck.slides.items.entries()) {
  const png=await deck.export({slide,format:"png",scale:1});
  await fs.writeFile(path.join(directory,"page-"+String(i+1).padStart(4,"0")+".png"),new Uint8Array(await png.arrayBuffer()));
}
await fs.writeFile(path.join(directory,"ページ対応.json"),JSON.stringify(index,null,2));
const pptx=await PresentationFile.exportPptx(deck);
await pptx.save(path.join(directory,lesson.automatic?"完成版.pptx":lesson.final?"確認用.pptx":"下書き.pptx"));

