import os, json, hmac, csv, io, re
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components
import storage as db
from pdf_export import make_pdf
from bs4 import BeautifulSoup
from media import image_bytes

st.set_page_config(page_title="Report Studio",page_icon="📝",layout="wide")
st.markdown("""<style>
.block-container{max-width:1040px;padding-top:2rem;padding-bottom:3rem}
[data-testid="stHeader"]{background:transparent}
h1,h2,h3{letter-spacing:-.025em}
div[data-testid="stMetric"]{background:white;border:1px solid #dce2ee;border-radius:12px;padding:14px}
</style>""",unsafe_allow_html=True)
def setting(key,default=None):
    if key in os.environ:return os.environ[key]
    try:return st.secrets.get(key,default)
    except (FileNotFoundError,Exception):return default
local=str(setting("LOCAL_DEMO","false")).lower() in ("true","1","yes")
password=setting("INSTRUCTOR_PASSWORD","")
url=setting("DATABASE_URL","")
base=setting("PUBLIC_BASE_URL","http://localhost:8501" if local else "")
if local and not url:url="sqlite:///report_studio.db"
problems=[]
if not isinstance(url,str) or not url:problems.append("DATABASE_URL is missing or is not a quoted string.")
elif not local and not url.startswith(("postgresql://","postgresql+psycopg://","postgres://")):problems.append("DATABASE_URL must be a PostgreSQL connection URL.")
if not isinstance(password,str) or not password:problems.append("INSTRUCTOR_PASSWORD is missing or is not a quoted string.")
elif not local and len(password)<16:problems.append("INSTRUCTOR_PASSWORD must be at least 16 characters.")
if not local and (not isinstance(base,str) or not base.startswith("https://")):problems.append("PUBLIC_BASE_URL must start with https://.")
if problems:
    st.title("Report Studio")
    st.error("The app is not configured. Contact the instructor or administrator.")
    # Names and validation rules only; never display secret values or lengths.
    with st.expander("Configuration diagnostics"):
        for problem in problems:st.write(problem)
        st.caption("Set values at the top level in Streamlit Secrets. Local testing only: LOCAL_DEMO=true.")
    st.stop()
@st.cache_resource
def connection(url):return db.engine(url)
try:e=connection(url)
except Exception:
    st.error("Could not connect to the report database. Contact the instructor.");st.stop()
editor=components.declare_component("report_editor",path=str(Path(__file__).parent/"editor"))
def pdf_factory(r,a):return make_pdf(r,a,base)
def logout():
    for key in ["rid","resume_code","admin","ack","last_payload"]:st.session_state.pop(key,None)
    st.rerun()
def download(r,label="Download original PDF"):
    st.download_button(label,r["pdf"],file_name=r["id"]+".pdf",mime="application/pdf",key="pdf_"+r["id"])
def results(r):
    a=db.assignment(e,r["assignment"]);m=db.metrics(r)
    st.success("Final report submitted. This copy cannot be edited.")
    st.title(a["title"]);st.write(r["student"]);st.caption(f'{r["id"]}  •  {db.timestamp(r["submitted"])}')
    cols=st.columns(3);cols[0].metric("Total elapsed",db.duration(m["elapsed"]));cols[1].metric("Page visible (observed)",db.duration(m["visible"]));cols[2].metric("Tab hidden events",m["tab_switches"])
    download(r);st.caption("The footer QR links to the exact stored PDF. Treat that link as private: anyone with the link can retrieve the PDF.")
    st.code(r["digest"],language=None);st.caption("SHA-256 fingerprint of the stored PDF.")
verify_token=st.query_params.get("verify")
if verify_token:
    st.caption("REPORT STUDIO / VERIFICATION")
    r=db.verify(e,verify_token)
    if not r:st.error("This submission link is invalid or unavailable.")
    else:
        st.success("Verified stored original")
        a=db.assignment(e,r["assignment"]);st.title(a["title"]);st.write(r["student"]);st.caption(f'{r["id"]}  •  Submitted {db.timestamp(r["submitted"])}')
        download(r);st.code(r["digest"],language=None);st.caption("SHA-256 fingerprint • Compare with the original document.")
    st.stop()

st.caption("REPORT STUDIO")
if st.session_state.get("rid"):
    r=db.report(e,st.session_state.rid)
    if not r:logout()
    if r["submitted"]:
        results(r)
        if st.button("Return to home"):logout()
        st.stop()
    a=db.assignment(e,r["assignment"])
    st.title(a["title"]);st.caption(f'{a["course"]}  /  {r["student"]}  /  {r["id"]}')
    if st.session_state.get("resume_code"):
        with st.expander("Your private resume code — save this for later",expanded=True):
            st.code(st.session_state.resume_code,language=None)
            st.caption("Keep this code private. It gives access to this report.")
    if a["instructions"]:st.info(a["instructions"])
    st.caption("Clipboard actions in the editor are blocked and logged. Tab visibility changes, editor focus changes, and approximate writing-session times are recorded. No other sites or screen content are collected. Activity is not proof of misconduct.")
    if not a["is_open"]:st.warning("This assignment is closed; you can save a draft, but final submission is disabled.")
    ack=st.session_state.get("ack",{})
    payload=editor(sections=json.loads(a["sections"]),content=json.loads(r["content"]),revision=r["revision"],started=r["start"],ack=ack,key="editor-"+r["id"],default=None)
    if isinstance(payload,dict):
        key=(payload.get("session"),payload.get("seq"))
        if st.session_state.get("last_payload")!=key:
            try:
                st.session_state.ack=db.save(e,r["id"],payload,pdf_factory)
                st.session_state.last_payload=key
            except Exception:
                st.session_state.ack={"error":"Database or PDF save failed. Keep this tab open and contact your instructor."}
                st.session_state.last_payload=key
            st.rerun()
    st.caption("Use + Figure for PNG/JPEG files and + Table for editable data. Type captions directly in their boxes. Before leaving, click Save draft and wait for confirmation.")
    if st.button("Leave report (save first)",key="leave"):logout()
    st.stop()

st.title("Report Studio")
st.write("Write structured reports, save your progress, and submit a verifiable PDF.")
if not st.session_state.get("admin"):
    t1,t2,t3=st.tabs(["Start report","Resume report","Instructor"])
    with t1:
        with st.form("start"):
            name=st.text_input("Your name",max_chars=150)
            code=st.text_input("Assignment access code",max_chars=32)
            st.info("Your instructor can review tab visibility, editor focus changes, clipboard attempts and writing-session timing. No browsing history or other tab contents are collected.")
            consent=st.checkbox("I understand the activity recording described above.")
            if st.form_submit_button("Open report",type="primary"):
                a=db.assignment(e,code)
                if not (name.strip() and consent):st.warning("Enter your name and acknowledge the recording notice.")
                elif not a or not a["is_open"]:st.error("Invalid or closed assignment.")
                else:
                    rid,token=db.start_report(e,a,name.strip())
                    st.session_state.rid=rid;st.session_state.resume_code=token;st.rerun()
    with t2:
        with st.form("resume"):
            token=st.text_input("Private resume code",type="password",max_chars=100)
            if st.form_submit_button("Resume"):
                r=db.resume(e,token)
                if not r:st.error("Invalid resume code.")
                else:st.session_state.rid=r["id"];st.session_state.resume_code=token;st.rerun()
    with t3:
        with st.form("login"):
            p=st.text_input("Instructor password",type="password")
            if st.form_submit_button("Sign in"):
                if hmac.compare_digest(p,str(password)):st.session_state.admin=True;st.rerun()
                else:st.error("Incorrect password.")
    st.stop()

st.subheader("Instructor workspace")
if st.button("Sign out"):logout()
tabs=st.tabs(["Assignments","Create assignment"])
with tabs[1]:
    with st.form("create"):
        title=st.text_input("Report title",max_chars=180,placeholder="Calorimetry lab report")
        course=st.text_input("Course",max_chars=100,placeholder="CHEM 121")
        instructions=st.text_area("General instructions",max_chars=10000)
        scaffold=st.text_area("Scaffold — one section per line, Title | guiding prompt",height=235,
           value="Purpose | Explain the goal of this experiment in your own words.\nMethods | Describe what you did and identify the variables.\nResults | Present observations and calculations. Include units.\nDiscussion | Interpret the results and explain sources of uncertainty.\nConclusion | Summarize the main finding and whether it supports your prediction.",max_chars=25000)
        if st.form_submit_button("Create assignment",type="primary"):
            sections=[]
            for line in scaffold.splitlines():
                if line.strip():
                    parts=line.split("|",1);sections.append({"title":parts[0].strip()[:160],"prompt":parts[1].strip()[:2500] if len(parts)>1 else ""})
            if not title.strip() or not course.strip() or not (1<=len(sections)<=30) or not all(s["title"] for s in sections):
                st.error("Enter a title, course and 1–30 valid sections.")
            else:
                code=db.create_assignment(e,title.strip(),course.strip(),instructions,sections);st.session_state.new_code=code;st.rerun()
with tabs[0]:
    if st.session_state.get("new_code"):st.success("Assignment created. Share access code: "+st.session_state.new_code)
    assignments=db.all_assignments(e)
    if not assignments:st.info("Create an assignment first.")
    else:
        chosen=st.selectbox("Select assignment",assignments,format_func=lambda x:x["course"]+" · "+x["title"]+" · "+x["code"])
        st.write("Access code");st.code(chosen["code"],language=None)
        st.caption("Open for submissions" if chosen["is_open"] else "Closed to submissions")
        if st.button("Close assignment" if chosen["is_open"] else "Reopen assignment"):
            db.toggle(e,chosen["code"],not chosen["is_open"]);st.rerun()
        rows=db.list_reports(e,chosen["code"])
        cols=st.columns(3);cols[0].metric("Reports started",len(rows));cols[1].metric("Submitted",sum(bool(r["submitted"]) for r in rows));cols[2].metric("Drafts",sum(not r["submitted"] for r in rows))
        summary=[]
        for r in rows:
            m=db.metrics(r);summary.append({"Report":r["id"],"Student":r["student"],"Status":"Submitted" if r["submitted"] else "Draft","Started (UTC)":db.timestamp(r["start"]),"Submitted (UTC)":db.timestamp(r["submitted"]) if r["submitted"] else "","Elapsed seconds":m["elapsed"],"Visible seconds":m["visible"],"Hidden seconds":m["hidden"],"Unobserved seconds":m["unobserved"],"Tab hidden events":m["tab_switches"],"Blocked actions":m["clipboard"]})
        if rows:
            st.dataframe(summary,use_container_width=True,hide_index=True)
            f=io.StringIO();w=csv.DictWriter(f,fieldnames=list(summary[0]));w.writeheader()
            # Protect spreadsheet users from formula injection in student names.
            for row in summary:w.writerow({k:("'"+v if isinstance(v,str) and v.startswith(("=","+","-","@","\t","\r")) else v) for k,v in row.items()})
            st.download_button("Export activity summary CSV",f.getvalue(),"report_activity.csv","text/csv")
            selected=st.selectbox("Inspect report",rows,format_func=lambda x:x["student"]+" · "+x["id"])
            if selected["submitted"]:
                download(selected);st.caption("Submitted "+db.timestamp(selected["submitted"]))
            else:st.caption("Draft, last saved "+db.timestamp(selected["updated"]))
            with st.expander("Report content"):
                numbers={"figure":0,"table":0}
                for s,h in zip(json.loads(chosen["sections"]),json.loads(selected["content"])):
                    st.subheader(s["title"])
                    soup=BeautifulSoup(h,"html.parser")
                    # Safe plain text plus a readable, numbered media preview.
                    for fig in soup.find_all("figure"):
                        table=fig.find("table"); img=fig.find("img"); cap=fig.find("figcaption")
                        caption=cap.get_text(" ",strip=True) if cap else ""
                        key="table" if table else "figure";numbers[key]+=1
                        label=f"{key.title()} {numbers[key]}. {caption}"
                        if table:
                            st.caption(label)
                            rows=[[cell.get_text(" ",strip=True) for cell in tr.find_all(["th","td"],recursive=False)] for tr in table.find_all("tr")]
                            if rows:st.dataframe(rows,use_container_width=True,hide_index=True)
                        elif img:
                            try:st.image(image_bytes(img.get("src")),caption=label)
                            except ValueError:st.warning("This figure is unavailable.")
                        fig.replace_with(f"[{label}]")
                    st.text(soup.get_text(" ",strip=True) or "(Blank)")
            log=json.loads(selected["events"])
            with st.expander("Activity event log"):
                st.caption("Browser events are approximate and may have benign causes. Client timestamps are not independently verified.")
                st.dataframe(log,use_container_width=True,hide_index=True)
                st.download_button("Download event log JSON",json.dumps(log,indent=2),selected["id"]+"_events.json","application/json")
