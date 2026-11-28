"""Add native editable text/image shapes, preserving untouched ZIP parts verbatim."""
import json,sys,zipfile,posixpath,uuid,copy
from pathlib import Path
from io import BytesIO
from lxml import etree as E
from pptx import Presentation
from pptx.util import Pt
from pptx.enum.shapes import MSO_SHAPE
from pptx.dml.color import RGBColor
from PIL import Image
N={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
R='http://schemas.openxmlformats.org/package/2006/relationships';C='http://schemas.openxmlformats.org/package/2006/content-types'
def xml(node):return E.tostring(node,xml_declaration=True,encoding='UTF-8',standalone=True)

from html.parser import HTMLParser
class RichText(HTMLParser):
 def __init__(self):
  super().__init__(convert_charrefs=True);self.stack=[];self.runs=[]
 def handle_starttag(self,tag,attrs):
  attrs=dict(attrs)
  if tag=='br':self.handle_data('\n');return
  red=attrs.get('color','').lower() in ('red','#ff0000','#c62828') or 'color:red' in attrs.get('style','').replace(' ','').lower()
  self.stack.append((tag,red,tag=='u',tag in ('b','strong')))
 def handle_endtag(self,tag):
  for i in range(len(self.stack)-1,-1,-1):
   if self.stack[i][0]==tag:del self.stack[i:];break
 def handle_data(self,data):
  self.runs.append((data,any(v[1] for v in self.stack),any(v[2] for v in self.stack),any(v[3] for v in self.stack)))
def rich(tf,value,size,bold=False):
 parser=RichText();parser.feed(value);tf.clear();tf.word_wrap=True
 para=tf.paragraphs[0]
 for value,red,underline,strong in parser.runs:
  for i,segment in enumerate(value.split('\n')):
   if i:para=tf.add_paragraph()
   run=para.add_run();run.text=segment;run.font.name='Meiryo';run.font.size=Pt(size);run.font.bold=bold or strong or red;run.font.underline=underline
   run.font.color.rgb=RGBColor(198,40,40) if red else RGBColor(24,53,77)

def replace_body(target,spec,W,H):
 tree=target.find('p:cSld/p:spTree',N);wanted=set(map(str,spec.get('target_ids',[])))
 selected=[sp for sp in tree.findall('p:sp',N) if sp.find('p:nvSpPr/p:cNvPr',N).get('id') in wanted]
 if not wanted or len(selected)!=len(wanted):raise ValueError('書き換える文章を選び直してください。')
 selected.sort(key=lambda sp:int(sp.find('p:spPr/a:xfrm/a:off',N).get('y')))
 bounds=[]
 for sp in selected:
  xf=sp.find('p:spPr/a:xfrm',N);off=xf.find('a:off',N);ext=xf.find('a:ext',N)
  bounds.append(tuple(int(v) for v in (off.get('x'),off.get('y'),ext.get('cx'),ext.get('cy'))))
 left=min(v[0] for v in bounds);top=min(v[1] for v in bounds);right=max(v[0]+v[2] for v in bounds);bottom=max(v[1]+v[3] for v in bounds)
 # Use free space inside the existing explanation panel, without moving any other shape.
 for sp in tree.findall('p:sp',N):
  if sp in selected or sp.find('p:txBody',N) is not None:continue
  xf=sp.find('p:spPr/a:xfrm',N)
  if xf is None:continue
  off=xf.find('a:off',N);ext=xf.find('a:ext',N)
  if off is None or ext is None:continue
  x,y,w,h=[int(v) for v in (off.get('x'),off.get('y'),ext.get('cx'),ext.get('cy'))]
  if x<=left and y<=top and x+w>=right and y+h>=bottom and w<W*.6:bottom=max(bottom,y+h-int(H*.02))
 anchor=selected[0];sizes=[int(v.get('sz'))/100 for v in anchor.findall('.//a:rPr',N) if v.get('sz')];size=sizes[0] if sizes else 18
 deck=Presentation();slide=deck.slides.add_slide(deck.slide_layouts[6]);box=slide.shapes.add_textbox(left,top,right-left,bottom-top)
 box.text_frame.margin_left=0;box.text_frame.margin_right=0;box.text_frame.margin_top=0;box.text_frame.margin_bottom=0
 rich(box.text_frame,spec['body'],size)
 old=anchor.find('p:txBody',N);anchor.replace(old,copy.deepcopy(box._element.find('{'+N['p']+'}txBody')))
 xf=anchor.find('p:spPr/a:xfrm',N);xf.find('a:off',N).set('x',str(left));xf.find('a:off',N).set('y',str(top));xf.find('a:ext',N).set('cx',str(right-left));xf.find('a:ext',N).set('cy',str(bottom-top))
 for sp in selected[1:]:tree.remove(sp)

def run(spec):
 with zipfile.ZipFile(spec['input']) as z: parts={n:z.read(n) for n in z.namelist()}
 pres=E.fromstring(parts['ppt/presentation.xml']);rels=E.fromstring(parts['ppt/_rels/presentation.xml.rels']);slides=pres.find('p:sldIdLst',N)
 size=pres.find('p:sldSz',N);W=int(size.get('cx'));H=int(size.get('cy'))
 rid=slides[spec['page']-1].get('{'+N['r']+'}id');rel=next(v for v in rels if v.get('Id')==rid)
 path=posixpath.normpath(posixpath.join('ppt',rel.get('Target'))).lstrip('/')
 if path.startswith('ppt/ppt/'):path=path[4:]
 target=E.fromstring(parts[path]);rp=posixpath.dirname(path)+'/_rels/'+posixpath.basename(path)+'.rels';tr=E.fromstring(parts[rp])
 if spec['mode']=='replace':
  replace_body(target,spec,W,H);parts[path]=xml(target)
  with zipfile.ZipFile(spec['output'],'w',zipfile.ZIP_DEFLATED) as z:
   for name,value in parts.items():z.writestr(name,value)
  return
 deck=Presentation();deck.slide_width=W;deck.slide_height=H;slide=deck.slides.add_slide(deck.slide_layouts[6]);slide.background.fill.solid();slide.background.fill.fore_color.rgb=RGBColor(255,255,255)
 same=spec['mode']=='same'
 if same:
  panelbg=slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,int(.62*W),0,int(.38*W),H);panelbg.fill.solid();panelbg.fill.fore_color.rgb=RGBColor(255,255,255);panelbg.line.fill.background()
 def text(value,x,y,w,h,size,bold=False):
  tf=slide.shapes.add_textbox(int(x*W),int(y*H),int(w*W),int(h*H)).text_frame;tf.word_wrap=True
  rich(tf,value,size,bold)
 text(spec['title'],.65 if same else .04,.05,.32 if same else .92,.11,20 if same else 30,True)
 text(spec['body'],.65 if same or spec.get('image') else .05,.18,.32 if same or spec.get('image') else .90,.35 if same and spec.get('image') else .65,18 if same else 22)
 if spec.get('image'):
  x,y,w,h=(.65,.56,.32,.32) if same else (.04,.20,.58,.65)
  iw,ih=Image.open(spec['image']).size;scale=min(w*W/iw,h*H/ih)
  slide.shapes.add_picture(spec['image'],int(x*W+(w*W-iw*scale)/2),int(y*H+(h*H-ih*scale)/2),width=int(iw*scale),height=int(ih*scale))
  text(spec.get('caption','生成AIによるイメージ図'),x,.90,w,.05,11)
 text('補足・追記',.65 if same else .04,.95,.30,.04,10)
 data=BytesIO();deck.save(data)
 with zipfile.ZipFile(data) as z:new={n:z.read(n) for n in z.namelist()}
 panel=E.fromstring(new['ppt/slides/slide1.xml']);pr=E.fromstring(new['ppt/slides/_rels/slide1.xml.rels']);token=uuid.uuid4().hex
 for item in list(pr):
  if item.get('Type').endswith('/image'):
   old=item.get('Id');newid='rIdAdd'+token+old;item.set('Id',newid)
   media=posixpath.normpath(posixpath.join('ppt/slides',item.get('Target')))
   dest='ppt/media/add-'+token+'-'+posixpath.basename(media);parts[dest]=new[media];item.set('Target','../media/'+posixpath.basename(dest))
   for node in panel.iter():
    if node.get('{'+N['r']+'}embed')==old:node.set('{'+N['r']+'}embed',newid)
  else:pr.remove(item)
 content=E.fromstring(parts['[Content_Types].xml'])
 for ext,mime in [('png','image/png'),('jpg','image/jpeg'),('jpeg','image/jpeg')]:
  if not any(v.get('Extension')==ext for v in content):E.SubElement(content,'{'+C+'}Default',Extension=ext,ContentType=mime)
 if same:
  tree=target.find('p:cSld/p:spTree',N);ids=[int(v.get('id')) for v in target.findall('.//p:cNvPr',N)];nextid=max(ids+[0])+1
  for node in list(tree)[2:]:
   if E.QName(node).localname=='graphicFrame':raise ValueError('表や埋め込みオブジェクトがあるページです。次ページへの補足追加を選んでください。')
   if E.QName(node).localname not in ('sp','pic','graphicFrame','grpSp','cxnSp'):continue
   xf=node.find('p:spPr/a:xfrm',N)
   if xf is None:xf=node.find('p:grpSpPr/a:xfrm',N)
   if xf is None:xf=node.find('p:xfrm',N)
   if xf is None:raise ValueError('このページは継承レイアウトを使っています。次ページへの補足追加を選んでください。')
   off=xf.find('a:off',N);ext=xf.find('a:ext',N)
   if off is not None:
    off.set('x',str(int(int(off.get('x'))*.60)));off.set('y',str(int(int(off.get('y'))*.60+H*.20)))
   if ext is not None:
    ext.set('cx',str(int(int(ext.get('cx'))*.60)));ext.set('cy',str(int(int(ext.get('cy'))*.60)))
   for textprops in node.iter():
    if E.QName(textprops).localname in ('rPr','defRPr','endParaRPr') and textprops.get('sz'):
     textprops.set('sz',str(int(int(textprops.get('sz'))*.60)))
  for node in list(panel.find('p:cSld/p:spTree',N))[2:]:
   for nv in node.findall('.//p:cNvPr',N):nextid+=1;nv.set('id',str(nextid))
   tree.append(node)
  tr.extend(list(pr));parts[path]=xml(target);parts[rp]=xml(tr)
 else:
  layout=next(v for v in tr if v.get('Type').endswith('/slideLayout'))
  pr.append(copy.deepcopy(layout));pr[-1].set('Id','rIdLayout'+token)
  panel.set('showMasterSp','0')
  newpath='ppt/slides/add-'+token+'.xml';parts[newpath]=xml(panel);parts['ppt/slides/_rels/add-'+token+'.xml.rels']=xml(pr)
  newid='rIdAdd'+token
  E.SubElement(rels,'{'+R+'}Relationship',Id=newid,Type=N['r']+'/slide',Target='slides/add-'+token+'.xml')
  entry=E.Element('{'+N['p']+'}sldId',id=str(max(int(v.get('id')) for v in slides)+1));entry.set('{'+N['r']+'}id',newid);slides.insert(spec['page'],entry)
  parts['ppt/presentation.xml']=xml(pres);parts['ppt/_rels/presentation.xml.rels']=xml(rels)
  E.SubElement(content,'{'+C+'}Override',PartName='/'+newpath,ContentType='application/vnd.openxmlformats-officedocument.presentationml.slide+xml')
 parts['[Content_Types].xml']=xml(content)
 with zipfile.ZipFile(spec['output'],'w',zipfile.ZIP_DEFLATED) as z:
  for name,value in parts.items():z.writestr(name,value)
if __name__=='__main__':run(json.loads(Path(sys.argv[1]).read_text(encoding='utf8')))
