import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'source'));import core
from docx import Document
with tempfile.TemporaryDirectory() as td:
 root=Path(td);doc=Document();doc.add_paragraph('翻译练习：春天。 English reference.');doc.save(root/'2024年12月_翻译.docx');(root/'2024年06月_作文.txt').write_text('作文题目：Reading helps students learn.',encoding='utf-8-sig')
 assert '春天' in core.extract(root/'2024年12月_翻译.docx')
 assert 'Reading' in core.extract(root/'2024年06月_作文.txt')
 old=core.config;cfg={**old(),'database_path':str(root/'formats.sqlite3')};core.config=lambda:cfg
 assert core.import_materials(root)==2
 assert {q['module'] for q in core.questions()}=={'作文','翻译'}
 core.config=old
print('DOCX/TXT extraction and module import: PASS')
