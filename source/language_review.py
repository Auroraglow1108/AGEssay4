"""Downloaded word frequencies and conservative grammar rules; guesses are opt-in."""
from functools import lru_cache
import re,json,math

@lru_cache(maxsize=1)
def lexicon():
 from symspellpy import SymSpell
 from core import RESOURCE
 base=RESOURCE/'assets/language'
 dictionary=SymSpell(max_dictionary_edit_distance=2,prefix_length=7)
 if not dictionary.load_dictionary(str(base/'frequency_dictionary_en.txt'),0,1):raise RuntimeError('英文词频库缺失')
 dictionary.load_bigram_dictionary(str(base/'frequency_bigramdictionary_en.txt'),0,2)
 return dictionary

@lru_cache(maxsize=1)
def grammar_rules():
 from core import RESOURCE
 return json.loads((RESOURCE/'assets/language/grammar-basic.json').read_text(encoding='utf8'))

def punctuation_spacing(text,language):
 text=re.sub(r'[ \t]+',' ',text).strip()
 text=re.sub(r'\s+([,.;:!?，。；：！？])',r'\1',text)
 if language=='en':
  # Preserve decimals, apostrophes and abbreviation dots; touch spacing only.
  text=re.sub(r'([,;:!?])(?=[A-Za-z])',r'\1 ',text)
  text=re.sub(r'(?<=[a-z])\.(?=[A-Z][a-z])','. ',text)
 return text

def contextual_candidates(text):
 dictionary=lexicon();output=[]
 def correct(match):
  phrase=match.group();suggestions=dictionary.lookup_compound(phrase,2,transfer_casing=True)
  return suggestions[0].term if suggestions else phrase
 # Keep all punctuation and apostrophes, including very small photographed commas.
 suggested=re.sub(r'[A-Za-z]+(?: +[A-Za-z]+)*',correct,text)
 if suggested!=text:output.append((suggested,'词频 + 二元上下文推测（可能改变原文拼写，需确认）'))
 grammar=text
 for rule in grammar_rules():
  grammar=re.sub(r'\b'+re.escape(rule['phrase'])+r'\b',rule['replacement'],grammar,flags=re.I)
 if grammar!=text:output.append((grammar,'基础语法规则建议（不是原图证据，需确认）'))
 return output


def visual_rank(text,confidence):
 words=re.findall(r"[A-Za-z]+",text.lower())
 if not words:return confidence
 d=lexicon();known=sum(w in d.words for w in words)/len(words)
 fragments=sum(len(w)==1 and w not in ('a','i') for w in words)/len(words)
 digit_letters=len(re.findall(r"[A-Za-z]\d|\d[A-Za-z]",text))/len(words)
 pairs=[math.log10(1+d.bigrams.get(a+' '+b,0)) for a,b in zip(words,words[1:])]
 context=sum(pairs)/max(1,len(pairs))
 return .5*confidence+.45*known+.04*context-.25*fragments-.2*digit_letters
