"""Offline PP-OCRv5 recognition with explicit, editable uncertainty review."""
from functools import lru_cache
from pathlib import Path
import base64,io,re

@lru_cache(maxsize=2)
def engine(language):
 from rapidocr_onnxruntime import RapidOCR
 from core import RESOURCE
 model=RESOURCE/'assets/ocr'/('en_PP-OCRv5_rec_mobile.onnx' if language.startswith('en') else 'ch_PP-OCRv5_rec_mobile.onnx')
 # Parentheses are explicit because Path / string has different precedence from +.
 return RapidOCR(rec_model_path=str(model),text_score=.10,det_limit_type='max',det_limit_side_len=1800,intra_op_num_threads=2,inter_op_num_threads=1,rec_batch_num=1)

@lru_cache(maxsize=1)
def dictionary():
 from spellchecker import SpellChecker
 return SpellChecker(distance=1)

def merge_fragments(items,language):
 """Restore left-to-right order where a detector splits one line into boxes."""
 import numpy as np
 rows=[]
 for box,text,score in sorted(items or [],key=lambda item:float(np.asarray(item[0])[:,1].mean())):
  b=np.asarray(box);x0,y0=b.min(axis=0);x1,y1=b.max(axis=0);center=(y0+y1)/2;h=max(1,y1-y0)
  row=next((r for r in rows if abs(r['center']-center)<min(r['height'],h)*.45),None)
  if row is None:row={'center':center,'height':h,'items':[]};rows.append(row)
  row['items'].append((x0,y0,x1,y1,str(text),float(score)))
 output=[]
 for row in sorted(rows,key=lambda r:r['center']):
  group=[]
  def flush():
   if not group:return
   x0=min(x[0] for x in group);y0=min(x[1] for x in group);x1=max(x[2] for x in group);y1=max(x[3] for x in group);text=''
   for item in group:
    word=item[4]
    if text and word and (language.startswith('en') or (text[-1].isascii() and text[-1].isalnum() and word[0].isascii() and word[0].isalnum())):text+=' '
    text+=word
   output.append(([[x0,y0],[x1,y0],[x1,y1],[x0,y1]],text,min(x[5] for x in group)))
  for item in sorted(row['items'],key=lambda x:x[0]):
   if group and item[0]-group[-1][2]>max(45,row['height']*2):flush();group=[]
   group.append(item)
  flush()
 return output

def ruled_lines(image):
 """Optional fallback for full-width notebook rules, without guessing text."""
 import numpy as np,cv2
 gray=cv2.cvtColor(np.asarray(image),cv2.COLOR_RGB2GRAY);h,w=gray.shape
 ys=np.flatnonzero((gray<220).sum(axis=1)>w*.82)
 groups=np.split(ys,np.where(np.diff(ys)>1)[0]+1)
 rules=[int(np.median(g)) for g in groups if len(g)]
 if len(rules)<3:return []
 gaps=np.diff(rules);spacing=float(np.median(gaps))
 if spacing<20 or np.std(gaps)/max(1,spacing)>.2:return []
 boxes=[];previous=0
 for end in rules+[h]:
  top=max(0,previous+int((end-previous)*.15)) if previous else 0;bottom=min(h,end+int((end-previous)*.15));ink=gray[top:bottom]<130
  yy,xx=np.where(ink)
  # Ignore empty margins and descender fragments below the last true line.
  if len(xx)>max(150,w*.35) and xx.max()-xx.min()>spacing and yy.max()-yy.min()>spacing*.25:
   left=max(0,int(xx.min())-8);right=min(w,int(xx.max())+9)
   boxes.append([[left,top],[right,top],[right,bottom],[left,bottom]])
  previous=end
 return boxes

def recognize_boxes(image,boxes,rec):
 import numpy as np
 array=np.asarray(image);crops=[]
 for b in boxes:
  x0,y0=b[0];x1,y1=b[2];crops.append(array[int(y0):int(y1),int(x0):int(x1)])
 results,_=rec.text_rec(crops)
 return [(box,text,float(score)) for box,(text,score) in zip(boxes,results) if text.strip()]


def recognize_chunks(image,boxes,rec):
 """Crop at measured pen gaps; short phrase views retain nearby punctuation."""
 import numpy as np
 from PIL import Image
 array=np.asarray(image);crops=[];counts=[]
 for box in boxes:
  x0,y0=box[0];x1,y1=box[2];row=array[int(y0):int(y1),int(x0):int(x1)]
  ink=np.asarray(Image.fromarray(row).convert('L'))<130;yy,xx=np.where(ink)
  if not len(xx):counts.append(0);continue
  top=max(0,int(yy.min())-4);bottom=min(len(row),int(yy.max())+5);row=row[top:bottom];ink=ink[top:bottom]
  cols=np.flatnonzero(ink.any(axis=0));words=np.split(cols,np.where(np.diff(cols)>max(10,len(row)*.16))[0]+1)
  start=int(words[0][0]);end=start;count=0
  for word in words:
   if word[-1]-start>len(row)*8 and end>start:
    crops.append(row[:,max(0,start-3):min(row.shape[1],end+5)]);count+=1;start=int(word[0])
   end=int(word[-1])
  crops.append(row[:,max(0,start-3):min(row.shape[1],end+5)]);counts.append(count+1)
 values,_=rec.text_rec(crops);output=[];index=0
 for box,count in zip(boxes,counts):
  group=values[index:index+count];index+=count
  if group:output.append((box,' '.join(x[0] for x in group).strip(),sum(x[1] for x in group)/count))
 return output

def recognize(path,language='en',recognizer=None):
 import numpy as np
 from PIL import Image,ImageOps,ImageFilter
 rec=recognizer or engine(language);p=Path(path);pages=[]
 if p.suffix.lower()=='.pdf':
  import pymupdf
  with pymupdf.open(p) as doc:
   for page in list(doc)[:6]:
    pix=page.get_pixmap(matrix=pymupdf.Matrix(2,2),alpha=False)
    pages.append(Image.frombytes('RGB',(pix.width,pix.height),pix.samples))
 else:
  with Image.open(p) as raw:pages=[ImageOps.exif_transpose(raw).convert('RGB')]
 lines=[]
 for page_no,im in enumerate(pages,1):
  im.thumbnail((2400,2400))
  enhanced=ImageOps.autocontrast(ImageOps.grayscale(im)).filter(ImageFilter.UnsharpMask(radius=1.4,percent=140,threshold=3)).convert('RGB')
  boxes=ruled_lines(im) if hasattr(rec,'text_rec') else []
  if boxes:
   if language=='en_deep':original=recognize_chunks(im,boxes,rec);alternate=recognize_chunks(enhanced,boxes,rec)
   else:
    original=recognize_boxes(im,boxes,rec);alternate=recognize_boxes(enhanced,boxes,rec)
    if language=='en':alternate+=recognize_chunks(im,boxes,rec)+recognize_chunks(enhanced,boxes,rec)
  else:
   original,_=rec(np.asarray(im));alternate,_=rec(np.asarray(enhanced))
   original=merge_fragments(original or alternate or [],language);alternate=merge_fragments(alternate or [],language)
  for box,text,confidence in original:
   if not str(text).strip():continue
   coords=np.asarray(box);x0,y0=coords.min(axis=0);x1,y1=coords.max(axis=0)
   candidates=[(str(text),float(confidence))]
   for other,word,score in alternate:
    b=np.asarray(other);a0,b0=b.min(axis=0);a1,b1=b.max(axis=0)
    overlap=max(0,min(x1,a1)-max(x0,a0))*max(0,min(y1,b1)-max(y0,b0))
    union=max(1,(x1-x0)*(y1-y0)+(a1-a0)*(b1-b0)-overlap)
    if overlap/union>.55:candidates.append((str(word),float(score)))
   if language.startswith('en'):
    from language_review import visual_rank
    candidates.sort(key=lambda x:-visual_rank(x[0],x[1]))
   else:candidates.sort(key=lambda x:-x[1])
   texts=list(dict.fromkeys(t for t,_ in candidates))
   selected=texts[0];best=candidates[0][1]
   crop=im.crop((max(0,int(x0)-8),max(0,int(y0)-8),min(im.width,int(x1)+8),min(im.height,int(y1)+8)))
   import cv2
   sharpness=float(cv2.Laplacian(np.asarray(crop.convert('L')),cv2.CV_64F).var())
   reasons=[]
   if boxes:reasons.append('手写行建议复核')
   if best<.90:reasons.append('低置信度')
   if len(texts)>1:reasons.append('候选不一致')
   if sharpness<300:reasons.append('疑似模糊')
   uncertain=bool(reasons)
   from language_review import punctuation_spacing,contextual_candidates
   notes={t:'原图 / 增强图字形候选' for t in texts}
   cleaned=punctuation_spacing(selected,'en' if language.startswith('en') else language)
   if cleaned!=selected:
    texts.insert(0,cleaned);notes[cleaned]='空格与标点间距整理（保留字母）';selected=cleaned;uncertain=True;reasons.append('间距整理')
   if language.startswith('en') and uncertain:
    for suggestion,note in contextual_candidates(selected):
     if suggestion not in texts:texts.append(suggestion);notes[suggestion]=note
   crop.thumbnail((1200,220));buf=io.BytesIO();crop.save(buf,format='PNG')
   lines.append({'text':selected,'original':str(text),'candidates':texts,'candidate_notes':notes,'confidence':round(best,3),'uncertain':uncertain,'reason':'、'.join(reasons),'sharpness':round(sharpness,1),'page':page_no,'crop':base64.b64encode(buf.getvalue()).decode()})
 if not lines:raise ValueError('未检测到可读文字。请换一张照片或手动输入；不会凭空补写文字。')
 return {'source_path':str(p.resolve()),'text':'\n'.join(x['text'] for x in lines),'lines':lines,'engine':'RapidOCR · PP-OCRv5','uncertain_count':sum(x['uncertain'] for x in lines)}
