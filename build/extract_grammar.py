from pathlib import Path

LANGUAGE = Path(__file__).resolve().parents[1] / 'assets/language'
import json,re
from lxml import etree
root=etree.parse(str(LANGUAGE / 'grammar-en.xml'),etree.XMLParser(resolve_entities=False,no_network=True))
rules=[]
for rule in root.findall('.//rule'):
 if rule.get('default')=='off' or any(x.get('default')=='off' for x in rule.iterancestors()):continue
 pattern=rule.find('pattern');suggestion=rule.find('.//suggestion')
 if pattern is None or suggestion is None or len(suggestion) or not suggestion.text:continue
 tokens=list(pattern)
 if not tokens or any(t.tag!='token' or t.attrib or len(t) or not t.text or not re.fullmatch('[A-Za-z]+',t.text.strip()) for t in tokens):continue
 replacement=suggestion.text.strip()
 if not re.fullmatch("[A-Za-z ]+",replacement):continue
 phrase=' '.join(t.text.strip() for t in tokens)
 if phrase.lower()==replacement.lower():continue
 rules.append({'id':rule.get('id',''),'phrase':phrase,'replacement':replacement})
(LANGUAGE / 'grammar-basic.json').write_text(json.dumps(rules,ensure_ascii=False),encoding='utf8')
print('safe literal grammar rules',len(rules));print(rules[:8])
