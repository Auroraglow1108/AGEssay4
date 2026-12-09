import unittest,sys,tempfile,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'source'))
import accounts,core,pdf_report

class Release15(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.folder=Path(self.tmp.name);self.cfg={**core.config(),'database_path':str(self.folder/'db.sqlite3'),'ai_mode':'gateway','service_url':''};self.cp=patch('core.config',return_value=self.cfg);self.dp=patch('core.DATA',self.folder);self.cp.start();self.dp.start();accounts.logout()
 def tearDown(self):accounts.logout();self.cp.stop();self.dp.stop();self.tmp.cleanup()
 def test_restart_remembers_account_and_logout_revokes_token(self):
  accounts.register('alice','Alice','fixture-password',remember=True);raw=accounts.session_path().read_bytes();self.assertNotIn(b'fixture-password',raw);accounts.logout();self.assertTrue(accounts.restore_session());self.assertEqual(accounts.current()['username'],'alice');accounts.logout(forget=True);accounts.session_path().write_bytes(raw);self.assertFalse(accounts.restore_session())
 def test_switch_and_password_change_keep_only_valid_session(self):
  accounts.register('alice','Alice','fixture-password',remember=True);old=accounts.session_path().read_bytes();accounts.update_profile('Alice',current_password='fixture-password',new_password='changed-password');updated=accounts.session_path().read_bytes();self.assertNotEqual(old,updated);accounts.logout();self.assertTrue(accounts.restore_session());accounts.logout();accounts.session_path().write_bytes(old);self.assertFalse(accounts.restore_session());accounts.register('bobby','Bob','another-password',remember=True);accounts.logout();self.assertTrue(accounts.restore_session());self.assertEqual(accounts.current()['username'],'bobby')
 def test_tampered_session_does_not_login(self):
  accounts.session_path().write_text('invalid encrypted token');self.assertFalse(accounts.restore_session());self.assertIsNone(accounts.current())
 def test_reduced_spelling_keeps_errors_and_scales_only_penalty(self):
  from spelling_policy import apply
  result={'score':8,'review':'测试','rewrite':'Correct text.','spelling':[{'original':'recieve'}]*10,'spelling_assessment':{'non_spelling_score':12,'ordinary_spelling_deduction':4,'reason':'测试分项'}}
  with patch('core.spellcheck',return_value=[]):out=apply(result,{'text':'test'})
  self.assertEqual(out['score'],11);self.assertEqual(len(out['spelling']),10);self.assertEqual(out['spelling_impact_factor'],.15);self.assertIn('1.5',out['spelling_policy_note'])
  with self.assertRaises(ValueError):apply({'score':9},{'text':'test'})
 def test_core_routes_weight_policy_after_adapter(self):
  r={'score':8,'review':'测试','rewrite':'Correct text.','spelling':[],'spelling_assessment':{'non_spelling_score':12,'ordinary_spelling_deduction':4}}
  with patch('core._grade',return_value=r) as adapter,patch('core.spellcheck',return_value=[]):out=core.grade({'text':'test','ignore_spelling':True})
  self.assertEqual(adapter.call_args[0][0]['spelling_impact_factor'],.15);self.assertEqual(out['score'],11)
 def test_pdf_has_real_bold_and_serif_fonts_and_action(self):
  import pymupdf
  record={'module':'作文','title':'测试标题','prompt':'Write about reading.','original':'Reading is useful.','result':{'score':11,'review':'中文点评引用 “Reading is useful.”','score_reason':'具体分数说明','rewrite':'Reading helps us learn.','suggestions':[{'action':'结合题目解释阅读经历。','reason':'需要具体例子。'}]}}
  path=pdf_report.export(record,self.folder/'report.pdf')
  with pymupdf.open(path) as doc:
   text=''.join(p.get_text() for p in doc);self.assertIn('结合题目解释阅读经历。',text);self.assertNotIn('\ufffd',text);names={font[3] for page in doc for font in page.get_fonts()};self.assertTrue(any('SourceSerif4' in name for name in names),names);self.assertTrue(any('Bold' in name or 'Semibold' in name for name in names),names)
 def test_prompt_selection_and_workbench_are_separate(self):
  from PySide6.QtWidgets import QApplication
  from PySide6.QtCore import QRect,Qt
  from photo_input import PhotoInputDialog
  from app import Window
  from PIL import Image
  qt=QApplication.instance() or QApplication([])
  image=self.folder/'image.png';Image.new('RGB',(800,500),'white').save(image)
  dialog=PhotoInputDialog(str(image));dialog.canvas.bounds=QRect(0,0,800,500);dialog.canvas.selection=QRect(40,50,400,200);self.assertEqual(dialog.canvas.selected_image().size().width(),400);dialog.canvas.rotate();self.assertEqual(dialog.canvas.image.width(),500)
  with patch('core.save_config'):
   window=Window();window.auto_import=lambda:None;self.assertFalse(window.essay.results.isVisible());self.assertEqual(window.stack.count(),8);window.workbench.loading(window.essay,{});window.stack.setCurrentWidget(window.workbench);window.workbench.failed('fixture error');self.assertFalse(window.workbench.pdf.isEnabled());window.workbench.go_back();self.assertIs(window.stack.currentWidget(),window.essay);window.close()

if __name__=='__main__':unittest.main()
