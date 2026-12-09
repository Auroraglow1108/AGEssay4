"""Crop and rotate locally before prompt OCR; no photograph upload."""
from PySide6.QtCore import Qt,QRect,QRectF,QPoint
from PySide6.QtGui import QImage,QImageReader,QTransform,QPainter,QColor,QPen
from PySide6.QtWidgets import QDialog,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QSpinBox

class CropCanvas(QWidget):
 def __init__(self,path):
  super().__init__();self.path=path;self.page_count=1
  if str(path).lower().endswith('.pdf'):
   import pymupdf
   with pymupdf.open(path) as document:self.page_count=len(document)
   self.load_page(0)
  else:
   reader=QImageReader(path);reader.setAutoTransform(True);self.image=reader.read()
  self.selection=QRect();self.anchor=None;self.bounds=QRect();self.setMinimumSize(300,220)
  if self.image.isNull():raise ValueError('无法读取照片，请使用 PNG 或 JPG。')
 def load_page(self,index):
  import pymupdf
  with pymupdf.open(self.path) as document:
   pix=document[index].get_pixmap(matrix=pymupdf.Matrix(2,2),alpha=False);self.image=QImage(pix.samples,pix.width,pix.height,pix.stride,QImage.Format_RGB888).copy()
  self.selection=QRect();self.update()
 def rotate(self):self.image=self.image.transformed(QTransform().rotate(90));self.selection=QRect();self.update()
 def paintEvent(self,event):
  p=QPainter(self);p.fillRect(self.rect(),QColor('#14161a'));size=self.image.size().scaled(self.size(),Qt.KeepAspectRatio);self.bounds=QRect((self.width()-size.width())//2,(self.height()-size.height())//2,size.width(),size.height());p.drawImage(self.bounds,self.image)
  if not self.selection.isNull():
   p.setBrush(QColor(255,255,255,35));p.setPen(QPen(QColor('#ff7078'),2));p.drawRect(self.selection)
 def mousePressEvent(self,event):
  if event.button()==Qt.LeftButton and self.bounds.contains(event.position().toPoint()):self.anchor=event.position().toPoint();self.selection=QRect(self.anchor,self.anchor);self.update()
 def mouseMoveEvent(self,event):
  if self.anchor is not None:self.selection=QRect(self.anchor,event.position().toPoint()).normalized().intersected(self.bounds);self.update()
 def mouseReleaseEvent(self,event):self.anchor=None
 def selected_image(self):
  if self.selection.width()<12 or self.selection.height()<12:return self.image
  b=self.bounds;s=self.selection;x=(s.x()-b.x())*self.image.width()/b.width();y=(s.y()-b.y())*self.image.height()/b.height();w=s.width()*self.image.width()/b.width();h=s.height()*self.image.height()/b.height();return self.image.copy(QRect(int(x),int(y),int(w),int(h)))

class PhotoInputDialog(QDialog):
 def __init__(self,path,parent=None):
  super().__init__(parent);self.setWindowTitle('选取题面 · 本地识别');self.resize(1060,780);box=QVBoxLayout(self);box.setContentsMargins(24,22,24,22)
  heading=QLabel('只选取本题文字');heading.setObjectName('heading');box.addWidget(heading);note=QLabel('拖动框选题面，避免把阅读题、答案和旁边栏目一起识别。未框选时使用整张图。');note.setWordWrap(True);note.setObjectName('muted');box.addWidget(note);self.canvas=CropCanvas(path);box.addWidget(self.canvas,1)
  row=QHBoxLayout()
  if self.canvas.page_count>1:
   row.addWidget(QLabel('PDF 页码'));pages=QSpinBox();pages.setRange(1,self.canvas.page_count);pages.valueChanged.connect(lambda value:self.canvas.load_page(value-1));row.addWidget(pages)
  rotate=QPushButton('旋转 90°');rotate.clicked.connect(self.canvas.rotate);row.addWidget(rotate);reset=QPushButton('重新选择');reset.clicked.connect(lambda:(setattr(self.canvas,'selection',QRect()),self.canvas.update()));row.addWidget(reset);row.addStretch();cancel=QPushButton('取消');cancel.clicked.connect(self.reject);row.addWidget(cancel);ok=QPushButton('识别选定题面');ok.setObjectName('primary');ok.clicked.connect(self.accept);row.addWidget(ok);box.addLayout(row)
 def save(self,path):
  if not self.canvas.selected_image().save(str(path),'PNG'):raise ValueError('无法保存选定区域。')
