from PySide6.QtWidgets import *
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
import accounts

class LoginDialog(QDialog):
 def __init__(self,host):
  super().__init__(host);self.host=host;self.jobs=0;self.setWindowTitle('AGEssay4 · 本地登录');self.resize(580,570)
  box=QVBoxLayout(self);box.setContentsMargins(30,28,30,28);box.setSpacing(16);title=QLabel('你的练习空间');title.setObjectName('heading');box.addWidget(title)
  note=QLabel('本机账号 · 登录后保持，切换账号时重新验证\n升级保留数据，暂不支持在线密码找回。');note.setWordWrap(True);note.setObjectName('muted');box.addWidget(note)
  self.mode=QComboBox();self.mode.addItems(['登录已有账号','创建新账号']);box.addWidget(self.mode)
  form=QFormLayout();form.setSpacing(14);self.username=QLineEdit();self.username.setPlaceholderText('登录账号，3–32 个字符');self.name=QLineEdit();self.name.setPlaceholderText('显示名称，可稍后修改');self.password=QLineEdit();self.password.setEchoMode(QLineEdit.Password);self.password.setPlaceholderText('密码至少 8 个字符');self.confirm=QLineEdit();self.confirm.setEchoMode(QLineEdit.Password)
  form.addRow('账号',self.username);form.addRow('显示名称',self.name);form.addRow('密码',self.password);form.addRow('确认密码',self.confirm);self.form=form;box.addLayout(form);self.mode.currentIndexChanged.connect(self.change_mode);self.change_mode()
  self.status=QLabel('首次创建账号时，已有的未登录历史会归入该账号。');self.status.setWordWrap(True);self.status.setObjectName('muted');box.addWidget(self.status);box.addStretch()
  row=QHBoxLayout();self.guest=QPushButton('暂不登录');self.guest.clicked.connect(self.guest_mode);self.enter=QPushButton('登录');self.enter.setObjectName('primary');self.enter.clicked.connect(self.submit);row.addWidget(self.guest);row.addStretch();row.addWidget(self.enter);box.addLayout(row);self.password.returnPressed.connect(self.submit)
 def change_mode(self):
  flag=self.mode.currentIndex()==1
  for field in [self.name,self.confirm]:field.setVisible(flag);self.form.labelForField(field).setVisible(flag)
  if hasattr(self,'enter'):self.enter.setText('创建并进入' if flag else '登录')
 def busy(self,flag):
  self.jobs=1 if flag else 0
  for field in [self.mode,self.username,self.name,self.password,self.confirm,self.enter,self.guest]:field.setEnabled(not flag)
 def submit(self):
  if self.jobs:return
  username=self.username.text();password=self.password.text();name=self.name.text();create=self.mode.currentIndex()==1
  if create and password!=self.confirm.text():self.status.setText('两次密码不一致。');return
  self.busy(True);self.status.setText('正在安全验证…')
  def done(user):self.password.clear();self.confirm.clear();self.accept()
  self.host.run(lambda:accounts.register(username,name,password,remember=True) if create else accounts.login(username,password,remember=True),done,lambda:self.busy(False),lambda error:self.status.setText(error))
 def guest_mode(self):accounts.logout(forget=True);self.accept()
 def reject(self):
  if self.jobs:return
  super().reject()

class ProfileDialog(QDialog):
 def __init__(self,host):
  super().__init__(host);self.host=host;self.jobs=0;self.avatar_path=None;user=accounts.current();self.setWindowTitle('AGEssay4 · 个人资料');self.resize(610,610)
  box=QVBoxLayout(self);box.setContentsMargins(28,24,28,24);box.setSpacing(14);title=QLabel('个人资料');title.setObjectName('heading');box.addWidget(title);box.addWidget(QLabel('登录账号：'+user['username']))
  self.preview=QLabel();self.preview.setFixedHeight(90)
  if user['avatar']:self.preview.setPixmap(QPixmap(user['avatar']).scaled(80,80,Qt.KeepAspectRatio,Qt.SmoothTransformation))
  else:self.preview.setText('尚未设置头像')
  box.addWidget(self.preview);self.choose=QPushButton('选择头像');self.choose.clicked.connect(self.select_avatar);box.addWidget(self.choose)
  self.name=QLineEdit(user['display_name']);self.old=QLineEdit();self.new=QLineEdit();self.confirm=QLineEdit()
  for field in [self.old,self.new,self.confirm]:field.setEchoMode(QLineEdit.Password)
  self.new.setPlaceholderText('不修改密码时留空');form=QFormLayout();form.setSpacing(12)
  for caption,field in [('显示名称',self.name),('当前密码',self.old),('新密码',self.new),('确认新密码',self.confirm)]:form.addRow(caption,field)
  box.addLayout(form);self.status=QLabel('头像会在本机裁为方形，不上传。密码至少 8 个字符。');self.status.setWordWrap(True);self.status.setObjectName('muted');box.addWidget(self.status);box.addStretch();row=QHBoxLayout();self.cancel=QPushButton('取消');self.cancel.clicked.connect(self.reject);self.save=QPushButton('保存');self.save.setObjectName('primary');self.save.clicked.connect(self.submit);row.addWidget(self.cancel);row.addStretch();row.addWidget(self.save);box.addLayout(row)
 def select_avatar(self):
  path,_=QFileDialog.getOpenFileName(self,'选择头像','','图片 (*.png *.jpg *.jpeg *.webp *.bmp)')
  if path:self.avatar_path=path;self.preview.setPixmap(QPixmap(path).scaled(80,80,Qt.KeepAspectRatio,Qt.SmoothTransformation))
 def busy(self,flag):
  self.jobs=1 if flag else 0
  for field in [self.name,self.old,self.new,self.confirm,self.choose,self.save,self.cancel]:field.setEnabled(not flag)
 def submit(self):
  if self.new.text()!=self.confirm.text():self.status.setText('两次新密码不一致。');return
  name=self.name.text();old=self.old.text();new=self.new.text();avatar=self.avatar_path;self.busy(True);self.status.setText('正在保存…')
  self.host.run(lambda:accounts.update_profile(name,avatar,old,new),lambda user:self.accept(),lambda:self.busy(False),lambda error:self.status.setText(error))
 def reject(self):
  if not self.jobs:super().reject()
