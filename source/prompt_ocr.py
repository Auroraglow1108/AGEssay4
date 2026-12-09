"""Prompt OCR with tested v4 detection, v5 mobile recognition and overlap repair."""
from functools import lru_cache
from pathlib import Path
import time,io,base64,re

@lru_cache(maxsize=1)
def engine(language):
 from rapidocr_onnxruntime import RapidOCR
 import core
 folder=core.RESOURCE/'assets/ocr';recognizer='en_PP-OCRv5_rec_mobile.onnx' if language=='en' else 'ch_PP-OCRv5_rec_mobile.onnx'
 return RapidOCR(rec_model_path=str(folder/recognizer),rec_batch_num=8,text_score=.12,det_limit_type="max",det_limit_side_len=1800,intra_op_num_threads=2,inter_op_num_threads=1)

def straighten(image):
 import cv2,numpy as np,math
 from PIL import Image
 gray=np.asarray(image.convert('L'));edges=cv2.Canny(gray,80,160);segments=cv2.HoughLinesP(edges,1,np.pi/180,80,minLineLength=max(70,image.width//7),maxLineGap=18);angles=[]
 for line in segments if segments is not None else []:
  x0,y0,x1,y1=np.asarray(line).reshape(-1);a=math.degrees(math.atan2(y1-y0,x1-x0))
  if abs(a)<10:angles.append(a)
 angle=float(np.median(angles)) if len(angles)>=4 else 0
 if abs(angle)<.7:return image,0
 matrix=cv2.getRotationMatrix2D((image.width/2,image.height/2),angle,1);rotated=cv2.warpAffine(np.asarray(image),matrix,image.size,flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_CONSTANT,borderValue=(255,255,255));return Image.fromarray(rotated),angle

def recognize(path,language='en'):
 import numpy as np
 from PIL import Image,ImageOps,ImageFilter
 from ocr_review import merge_fragments
 from language_review import punctuation_spacing
 started=time.monotonic();p=Path(path)
 if p.suffix.lower()=='.pdf':
  import pymupdf
  with pymupdf.open(p) as document:
   if not len(document):raise ValueError('PDF 没有页面。')
   pix=document[0].get_pixmap(matrix=pymupdf.Matrix(2,2),alpha=False);image=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
 else:
  with Image.open(p) as raw:image=ImageOps.exif_transpose(raw).convert('RGB')
 image.thumbnail((2200,2200));image,angle=straighten(image);rec=engine(language)
 values,_=rec(np.asarray(image),use_cls=True);values=values or []
 # Tighten overlapping detector boxes so neighboring punctuation/letters are not read twice.
 refinements=[];crops=[]
 for i,(box,text,confidence) in enumerate(values):
  b=np.asarray(box);x0,y0=b.min(axis=0);x1,y1=b.max(axis=0);left=x0;right=x1
  for j,(other,_,_) in enumerate(values):
   if i==j:continue
   q=np.asarray(other);a0,b0=q.min(axis=0);a1,b1=q.max(axis=0)
   if abs((b0+b1-y0-y1)/2)>max(y1-y0,b1-b0)*.35:continue
   if a0<x0<a1 and a1-x0>3:left=max(left,a1)
   if x0<a0<x1 and x1-a0>3:right=min(right,a0)
  if right-left>20 and (left>x0+3 or right<x1-3):
   refinements.append(i);crops.append(np.asarray(image.crop((int(left),max(0,int(y0)-3),int(right),min(image.height,int(y1)+3)))))
 if crops:
  rescored,_=rec.text_rec(crops)
  for i,(text,confidence) in zip(refinements,rescored):
   if confidence>.85:
    original=values[i][1]
    if original and original[-1] in ':;,.?!' and text and text[-1] not in ':;,.?!':text+=original[-1]
    values[i]=(values[i][0],text,min(float(values[i][2]),.89))
 values=merge_fragments(values,language)
 if not values or sum(len(re.findall(r'[A-Za-z\u4e00-\u9fff]',v[1])) for v in values)<5:raise ValueError('选定区域未检测到可读文字，请重新框选清晰题面或手动输入。')
 # Only difficult crops are re-recognized; never re-run the whole page by default.
 low=[i for i,(_,_,confidence) in enumerate(values) if confidence<.86][:12];alternates={}
 if low:
  crops=[]
  for i in low:
   b=np.asarray(values[i][0]);x0,y0=b.min(axis=0);x1,y1=b.max(axis=0);crop=image.crop((max(0,int(x0)-4),max(0,int(y0)-4),min(image.width,int(x1)+4),min(image.height,int(y1)+4)));crop=ImageOps.autocontrast(crop.convert('L')).filter(ImageFilter.UnsharpMask(1,130,3)).convert('RGB');crops.append(np.asarray(crop))
  results,_=rec.text_rec(crops)
  alternates={index:value for index,value in zip(low,results)}
 lines=[]
 for index,(box,text,confidence) in enumerate(values):
  if language=='zh' and not re.search(r'[\u4e00-\u9fff]',text):continue
  if language=='en' and not re.search(r'[A-Za-z]',text):continue
  options=[(text,float(confidence))]
  if index in alternates:options.append((alternates[index][0],float(alternates[index][1])))
  options.sort(key=lambda row:-row[1]);selected,best=options[0];selected=punctuation_spacing(selected,language);candidates=list(dict.fromkeys([selected]+[t for t,c in options]));reasons=[]
  numeric=re.sub(r'(?<=\d)[oO](?=\b|\d)','0',selected) if language=='en' else selected
  if numeric!=selected:
   candidates=list(dict.fromkeys([numeric]+candidates));selected=numeric;reasons.append('数字中的 0/O 混淆，请核对原图')
  if best<.90:reasons.append('字形不确定')
  if len({t for t,c in options})>1:reasons.append('增强候选不一致')
  if language=='en' and re.search(r'[\u4e00-\u9fff\ufffd]',selected):reasons.append('语言异常，请确认框选范围')
  if language=='zh' and not re.search(r'[\u4e00-\u9fff]',selected) and len(selected)>12:reasons.append('可能含旁边英文栏目')
  b=np.asarray(box);x0,y0=b.min(axis=0);x1,y1=b.max(axis=0);crop=image.crop((max(0,int(x0)-5),max(0,int(y0)-5),min(image.width,int(x1)+5),min(image.height,int(y1)+5)));crop.thumbnail((1200,220));buffer=io.BytesIO();crop.save(buffer,format='PNG')
  lines.append({'text':selected,'original':text,'candidates':candidates,'candidate_notes':{t:'题面原图 / 局部增强候选，保留原字词' for t in candidates},'confidence':round(best,3),'uncertain':bool(reasons),'reason':'、'.join(reasons),'page':1,'crop':base64.b64encode(buffer.getvalue()).decode()})
 if not lines:raise ValueError('没有识别到所选语言的题面，请重新框选：作文选英文题目，翻译选中文原文。')
 return {'source_path':str(p.resolve()),'text':'\n'.join(line['text'] for line in lines),'lines':lines,'engine':'RapidOCR · PP-OCRv4 检测 / PP-OCRv5 题面识别','uncertain_count':sum(line['uncertain'] for line in lines),'seconds':round(time.monotonic()-started,2),'deskew_degrees':round(angle,2),'retry_lines':len(low),'prompt_mode':True}
