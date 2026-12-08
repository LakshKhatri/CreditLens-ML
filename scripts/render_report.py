"""Render the Word-exported PDF and inspect page text with bundled document tools."""
from pathlib import Path
import json
from pypdf import PdfReader
import pypdfium2 as pdfium
from PIL import Image, ImageOps, ImageDraw
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'documentation/rendered';OUT.mkdir(exist_ok=True)
path=ROOT/'documentation/CreditLens_Final_Report.pdf'
r=PdfReader(path)
pdf=pdfium.PdfDocument(str(path))
pages=[]
for i,page in enumerate(pdf):
    im=page.render(scale=1.35).to_pil();im.save(OUT/f'page-{i+1:02}.png')
    text=r.pages[i].extract_text()
    pages.append(dict(page=i+1,words=len(text.split()),text=text))
    assert len(text.split())>30,(i+1,'unexpected nearly empty page')
for start in range(0,len(pdf),6):
    sheet=Image.new('RGB',(1200,1740),'#d9dfe3');d=ImageDraw.Draw(sheet)
    for j,i in enumerate(range(start,min(start+6,len(pdf)))):
        im=Image.open(OUT/f'page-{i+1:02}.png');im.thumbnail((570,810))
        x=15+(j%2)*600;y=25+(j//2)*575
        # Six pages arranged in three columns, two rows.
        x=10+(j%3)*400;y=25+(j//3)*860
        im=ImageOps.contain(im,(380,810));sheet.paste(im,(x,y));d.text((x,y-18),f'Page {i+1}',fill='black')
    sheet.save(OUT/f'contact-{start//6+1}.png')
(OUT/'page-audit.json').write_text(json.dumps(pages,indent=2),encoding='utf-8')
print(json.dumps({'pages':len(r.pages),'page_word_counts':[x['words'] for x in pages]}))
