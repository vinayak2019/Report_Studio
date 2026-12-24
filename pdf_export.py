from io import BytesIO
from xml.sax.saxutils import escape
from urllib.parse import urlencode
from bs4 import BeautifulSoup, NavigableString
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether, Image, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.graphics import renderPDF
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from pathlib import Path
import json
from storage import metrics,duration,timestamp
from media import image_bytes

FONT=Path(__file__).parent/"fonts"
if (FONT/"DejaVuSans.ttf").exists():
    for n,f in [("Body","DejaVuSans.ttf"),("Body-Bold","DejaVuSans-Bold.ttf"),("Body-Italic","DejaVuSans-Oblique.ttf"),("Body-BoldItalic","DejaVuSans-BoldOblique.ttf")]:
        pdfmetrics.registerFont(TTFont(n,str(FONT/f)))
    pdfmetrics.registerFontFamily("Body",normal="Body",bold="Body-Bold",italic="Body-Italic",boldItalic="Body-BoldItalic")
    regular,bold="Body","Body-Bold"
else: regular,bold="Helvetica","Helvetica-Bold"
def inline(node):
    if isinstance(node,NavigableString): return escape(str(node))
    t=node.name
    if t=="br":return "<br/>"
    inner="".join(inline(child) for child in node.children)
    tag={"strong":"b","em":"i","strike":"strike","s":"strike","b":"b","i":"i","u":"u","sup":"super","sub":"sub"}.get(t)
    return f"<{tag}>{inner}</{tag}>" if tag else inner
def flow_html(html,styles,numbers=None):
    if numbers is None: numbers={"figure":0,"table":0}
    soup=BeautifulSoup(html,"html.parser"); out=[]
    blocks={"p","div","h2","h3","blockquote","ul","ol","li","figure"}
    def walk(nodes,style="body"):
        pending=""
        def flush():
            nonlocal pending
            if BeautifulSoup(pending,"html.parser").get_text(strip=True):
                out.append(Paragraph(pending,styles[style]))
            pending=""
        for node in nodes:
            if getattr(node,"name",None) in blocks:
                flush(); t=node.name
                if t=="figure":
                    table=node.find("table")
                    image=node.find("img")
                    caption=node.find("figcaption")
                    content=inline(caption) if caption else ""
                    if table:
                        numbers["table"]+=1
                        cap=Paragraph(f"<b>Table {numbers['table']}.</b> {content}",styles["table_caption"])
                        rows=table.find_all("tr")
                        data=[[Paragraph(inline(cell) or " ",styles["cell_header"] if i==0 else styles["cell"]) for cell in row.find_all(["td","th"],recursive=False)] for i,row in enumerate(rows)]
                        if data:
                            width=len(data[0])
                            body=Table([[cap]+[""]*(width-1)]+data,colWidths=[504/width]*width,repeatRows=2,splitByRow=1,splitInRow=1,hAlign="LEFT",spaceBefore=8)
                            body.setStyle(TableStyle([("SPAN",(0,0),(-1,0)),("BACKGROUND",(0,1),(-1,1),colors.HexColor("#eeeaf9")),("GRID",(0,1),(-1,-1),0.4,colors.HexColor("#ccd3e1")),("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),("LEFTPADDING",(0,0),(-1,-1),6),("RIGHTPADDING",(0,0),(-1,-1),6)]))
                            out.extend([body,Spacer(1,10)])
                    elif image:
                        numbers["figure"]+=1
                        im=Image(BytesIO(image_bytes(image.get("src"))))
                        scale=min(490/im.imageWidth,330/im.imageHeight,1)
                        im.drawWidth=im.imageWidth*scale; im.drawHeight=im.imageHeight*scale; im.hAlign="CENTER"
                        cap=Paragraph(f"<b>Figure {numbers['figure']}.</b> {content}",styles["figure_caption"])
                        out.append(KeepTogether([Spacer(1,8),im,Spacer(1,5),cap]))
                elif t in {"ul","ol"}:
                    for i,li in enumerate(node.find_all("li",recursive=False),1):
                        out.append(Paragraph((f"{i}. " if t=="ol" else "• ")+inline(li),styles["bullet"]))
                elif t in {"h2","h3"}: walk(node.children,"heading")
                else: walk(node.children,style)
            else: pending+=inline(node)
        flush()
    walk(soup.children)
    return out
def make_pdf(r,a,base):
    url=base.rstrip("/")+"/?"+urlencode({"verify":r["verify_token"]})
    buffer=BytesIO(); doc=SimpleDocTemplate(buffer,pagesize=letter,leftMargin=48,rightMargin=48,topMargin=46,bottomMargin=96,title=a["title"],author=r["student"])
    purple=colors.HexColor("#4b3ca4"); dark=colors.HexColor("#162339")
    styles={
      "title":ParagraphStyle("title",fontName=bold,fontSize=21,leading=26,textColor=dark,spaceAfter=13),
      "meta":ParagraphStyle("meta",fontName=regular,fontSize=9,leading=14,textColor=colors.HexColor("#495973"),spaceAfter=6),
      "section":ParagraphStyle("section",fontName=bold,fontSize=13,leading=17,textColor=purple,spaceBefore=15,spaceAfter=6,keepWithNext=True),
      "body":ParagraphStyle("body",fontName=regular,fontSize=10.5,leading=16,spaceAfter=7,wordWrap="CJK"),
      "heading":ParagraphStyle("heading",fontName=bold,fontSize=11,leading=15,spaceAfter=6,keepWithNext=True),
      "bullet":ParagraphStyle("bullet",fontName=regular,fontSize=10.5,leading=15,leftIndent=12,spaceAfter=4),
      "table_caption":ParagraphStyle("table_caption",fontName=regular,fontSize=10,leading=14,spaceBefore=10,spaceAfter=5,keepWithNext=True),
      "figure_caption":ParagraphStyle("figure_caption",fontName=regular,fontSize=10,leading=14,spaceAfter=10),
      "cell":ParagraphStyle("cell",fontName=regular,fontSize=9,leading=12,wordWrap="CJK"),
      "cell_header":ParagraphStyle("cell_header",fontName=bold,fontSize=9,leading=12,wordWrap="CJK")}
    m=metrics(r)
    story=[Paragraph(escape(a["course"]),styles["meta"]),Paragraph(escape(a["title"]),styles["title"]),
           Paragraph("Student: "+escape(r["student"]),styles["meta"]),
           Paragraph("Submitted: "+timestamp(r["submitted"])+" | Report: "+r["id"],styles["meta"]),
           Paragraph("Elapsed: "+duration(m["elapsed"])+" | Observed page visible: "+duration(m["visible"]),styles["meta"])]
    numbers={"figure":0,"table":0}
    for s,h in zip(json.loads(a["sections"]),json.loads(r["content"])):
        story.append(Paragraph(escape(s["title"]),styles["section"])); story.extend(flow_html(h,styles,numbers))
    def footer(c,d):
        c.saveState(); c.setStrokeColor(colors.HexColor("#d7ddeb")); c.line(48,79,564,79)
        c.setFont(bold,8); c.setFillColor(dark); c.drawString(48,65,r["id"]+"  |  "+timestamp(r["submitted"]))
        c.setFont(regular,7.5); c.drawString(48,51,"Elapsed: "+duration(m["elapsed"])+"  •  Scan to retrieve the stored original PDF.")
        c.drawString(48,38,"Page "+str(d.page)); c.linkURL(url,(48,34,470,72),relative=0)
        qr=QrCodeWidget(url); x1,y1,x2,y2=qr.getBounds(); size=58
        drawing=Drawing(size,size,transform=[size/(x2-x1),0,0,size/(y2-y1),0,0]); drawing.add(qr)
        renderPDF.draw(drawing,c,506,14); c.linkURL(url,(506,14,564,72),relative=0); c.restoreState()
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return buffer.getvalue()
