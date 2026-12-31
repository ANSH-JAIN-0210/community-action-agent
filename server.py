import os
from outreach import permitted, deliver
import math
import hashlib
import secrets
import threading
import time
import json
import urllib.request
import urllib.parse
import psycopg
from psycopg.rows import dict_row
from flask import Flask, request, abort, jsonify, send_file

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 8192
areas = ["Scams","Employment","Education","Food","Civic","Energy","Accessibility","Research"]

def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row, connect_timeout=8)

def setup():
    with connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS cases(
          id bigint generated always as identity primary key, owner text, area text,
          details text, amount float8, action int, success boolean,
          created timestamptz default now(), due timestamptz default now(),
          stage int default 0, result text default '')""")
        db.execute("""CREATE TABLE IF NOT EXISTS model(
          area text, action int, weights float8[], samples int default 0,
          primary key(area,action))""")
        db.execute("""ALTER TABLE cases ADD COLUMN IF NOT EXISTS recipient text,
            ADD COLUMN IF NOT EXISTS stop_key text,
            ADD COLUMN IF NOT EXISTS mail_status text,
            ADD COLUMN IF NOT EXISTS attempts int default 0""")
        for area in areas:
            for action in (2,3):
                db.execute("INSERT INTO model VALUES(%s,%s,ARRAY[0,0],0) ON CONFLICT DO NOTHING",(area,action))

def features(amount):
    return [1, math.log1p(amount)/10]

def predict(weights, amount):
    value = sum(w*x for w,x in zip(weights,features(amount)))
    return 1/(1+math.exp(-value))

def update(weights, amount, success):
    error = int(success)-predict(weights,amount)
    return [w+0.25*error*x for w,x in zip(weights,features(amount))]

def owner():
    token = request.headers.get("Authorization","")
    if len(token)!=64:
        abort(401)
    return hashlib.sha256(token.encode()).hexdigest()

@app.get("/")
def home():
    return send_file("index.html")

@app.get("/<any(agent.js,ui.js):script>")
def scripts(script):
    return send_file(script)

@app.get("/health")
def health():
    with connect() as db:
        db.execute("SELECT 1 FROM model")
    return "ok"

@app.route("/api/cases",methods=["GET","POST"])
def cases():
    user = owner()
    with connect() as db:
        if request.method=="POST":
            data = request.get_json()
            if not isinstance(data,dict) or data.get("area") not in areas:
                abort(400)
            details = data.get("details")
            if not isinstance(details,str) or not details.strip() or len(details)>1500:
                abort(400)
            try:
                amount = float(data["number"])
            except (KeyError,TypeError,ValueError,OverflowError):
                abort(400)
            if not 0<=amount<=1e12 or (data["area"]=="Education" and amount>100):
                abort(400)
            recipient = data.get("recipient","")
            if not isinstance(recipient,str):
                abort(400)
            recipient = recipient.strip().lower()
            if recipient:
                if not permitted(recipient) or data.get("consent") is not True:
                    return jsonify(error="Email unavailable for this address. Check the approved recipients and sender configuration."),400
                db.execute("SELECT pg_advisory_xact_lock(hashtext(%s))",(recipient,))
                count = db.execute("SELECT count(*) AS n FROM cases WHERE recipient=%s AND created>now()-interval '24 hours'",(recipient,)).fetchone()
                if count["n"]>=2:
                    return jsonify(error="Daily outreach limit reached for this address."),429
            rows = db.execute("SELECT * FROM model WHERE area=%s ORDER BY action",(data["area"],)).fetchall()
            choice = secrets.choice(rows) if secrets.randbelow(5)==0 else max(rows,key=lambda r:predict(r["weights"],amount))
            db.execute("INSERT INTO cases(owner,area,details,amount,action,recipient,stop_key) VALUES(%s,%s,%s,%s,%s,%s,%s)",
                       (user,data["area"],details,amount,choice["action"],recipient or None,secrets.token_hex(32)))
        records = db.execute("SELECT id,area,details,amount,action,success,created,stage,result,recipient,mail_status FROM cases WHERE owner=%s ORDER BY id DESC",(user,)).fetchall()
        stats = db.execute("SELECT area,action,samples,weights FROM model").fetchall()
        return jsonify(records=records,stats=stats)

@app.post("/api/outcome/<int:case_id>")
def outcome(case_id):
    data = request.get_json()
    if not isinstance(data,dict) or type(data.get("success")) is not bool:
        abort(400)
    with connect() as db:
        case = db.execute("""UPDATE cases SET success=%s WHERE id=%s AND owner=%s
            AND success IS NULL RETURNING area,action,amount""",(data["success"],case_id,owner())).fetchone()
        if not case:
            abort(409)
        key = (case["area"],case["action"])
        model = db.execute("SELECT weights FROM model WHERE area=%s AND action=%s FOR UPDATE",key).fetchone()
        weights = update(model["weights"],case["amount"],data["success"])
        db.execute("UPDATE model SET weights=%s,samples=samples+1 WHERE area=%s AND action=%s",(weights,*key))
    return jsonify(saved=True)

def action(case):
    area, amount = case["area"],case["amount"]
    if area=="Research":
        query = urllib.parse.urlencode({"search":case["details"][:250],"per-page":3,"select":"title,doi"})
        with urllib.request.urlopen("https://api.openalex.org/works?"+query,timeout=6) as response:
            papers = json.load(response)["results"]
        return "\n".join(p["title"]+" "+(p["doi"] or "") for p in papers) or "No matching papers found."
    if area=="Scams":
        terms = ["otp","upi pin","advance payment","deposit","registration fee","urgent","processing fee"]
        hits = [term for term in terms if term in case["details"].lower()]
        return "Flagged phrases: "+(", ".join(hits) or "none found")+". Verify independently."
    if area=="Food":
        return f"Pickup request draft: Can you collect {amount:g} surplus meals? Please confirm time and location."
    if area=="Energy":
        return f"Baseline recorded. Compare the next comparable day with {amount:g} kWh."
    if area=="Education":
        return "Practice: explain "+case["details"][:180]+" from memory, then write an example and check it against your notes."
    return {"Employment":"Draft: Could you confirm the vacancy and the skills required for an interview?",
            "Civic":"Repair request draft: Please inspect this issue and provide a ticket number. ",
            "Accessibility":"Support request draft: Please provide an accessible way to complete this task. "}[area]+case["details"]

@app.route("/stop/<key>",methods=["GET","POST"])
def stop(key):
    if request.method=="GET":
        return '<form method="post"><button>Stop email reminders for this case</button></form>'
    with connect() as db:
        if not db.execute("UPDATE cases SET mail_status='Stopped' WHERE stop_key=%s AND recipient IS NOT NULL",(key,)).rowcount:
            abort(404)
    return "Email reminders stopped."

def tick():
    with connect() as db:
        case = db.execute("""SELECT * FROM cases WHERE success IS NULL AND stage<4 AND due<=now()
             ORDER BY due LIMIT 1 FOR UPDATE SKIP LOCKED""").fetchone()
        if not case:
            return False
        result = case["result"]
        if case["stage"]==0:
            try:
                result = action(case)
            except (OSError,ValueError,KeyError):
                result = "Search unavailable. Try the manual search link."
        status = case["mail_status"]
        if case["recipient"] and (not status or status.startswith("Accepted") or status=="Retrying"):
            status = deliver(case,result)
            if status is None and case["attempts"]<2:
                db.execute("""UPDATE cases SET result=%s,attempts=attempts+1,mail_status='Retrying',
                    due=now()+interval '15 minutes' WHERE id=%s""",(result,case["id"]))
                return True
            status = status or "Email failed"
        db.execute("""UPDATE cases SET result=%s,stage=stage+1,due=now()+interval '24 hours',
                     mail_status=%s,attempts=0 WHERE id=%s""",(result,status,case["id"]))
        return True

def worker():
    while True:
        try:
            if tick():
                continue
        except psycopg.Error:
            app.logger.error("Database unavailable, retrying")
        time.sleep(5)

if __name__=="__main__":
    setup()
    threading.Thread(target=worker,daemon=True).start()
    from gunicorn.app.wsgiapp import run
    import sys
    sys.argv = ["gunicorn","--bind","0.0.0.0:"+os.environ.get("PORT","8000"),"--threads","4","server:app"]
    run()
