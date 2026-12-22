import os
from flask import Flask, render_template, request, redirect, url_for, flash
from db import get_db_connection
from mysql.connector import Error
from threading import Timer
import webbrowser

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY") or os.urandom(24)

def page_error(message):
    return render_template("error.html", message=message)

@app.route("/")
def dashboard():
    con = get_db_connection()
    if con is None: return page_error("MySQL connection failed. Check db.py.")
    cur = con.cursor(dictionary=True)
    try:
        cur.execute("SELECT COUNT(*) n FROM owners"); owners = cur.fetchone()["n"]
        cur.execute("SELECT COUNT(*) n FROM vehicles"); vehicles = cur.fetchone()["n"]
        cur.execute("SELECT COUNT(*) n FROM rfid_cards WHERE card_status='ACTIVE'"); cards = cur.fetchone()["n"]
        cur.execute("SELECT COALESCE(SUM(toll_amount),0) n FROM toll_transactions WHERE payment_status='SUCCESS'"); revenue = cur.fetchone()["n"]
        cur.execute("SELECT COUNT(*) n FROM toll_transactions WHERE DATE(transaction_time)=CURDATE()"); today = cur.fetchone()["n"]
        cur.execute("""SELECT tt.transaction_id,tt.toll_amount,tt.transaction_time,tt.payment_status,
          v.vehicle_number,o.full_name,tg.gate_name FROM toll_transactions tt
          JOIN vehicles v ON tt.vehicle_id=v.vehicle_id JOIN owners o ON v.owner_id=o.owner_id
          JOIN toll_gates tg ON tt.gate_id=tg.gate_id ORDER BY tt.transaction_time DESC LIMIT 8""")
        recent = cur.fetchall()
        cur.execute("SELECT rfid_uid,balance FROM rfid_cards WHERE card_status='ACTIVE' AND balance<100 ORDER BY balance LIMIT 5")
        low = cur.fetchall()
        return render_template("dashboard.html", total_owners=owners,total_vehicles=vehicles,
          active_cards=cards,total_collection=revenue,today_transactions=today,
          recent_transactions=recent,low_balance_cards=low)
    except Error as e: return page_error(str(e))
    finally: cur.close(); con.close()

@app.route("/owners", methods=["GET","POST"])
def owners():
    con=get_db_connection()
    if con is None: return page_error("MySQL connection failed.")
    cur=con.cursor(dictionary=True)
    try:
        if request.method=="POST":
            data=[request.form.get(k,"").strip() for k in ("full_name","email","phone","address")]
            if not all(data): flash("Fill in all fields.","error")
            else:
                try:
                    cur.execute("INSERT INTO owners(full_name,email,phone,address) VALUES(%s,%s,%s,%s)",tuple(data))
                    con.commit(); flash("Owner registered.","success"); return redirect(url_for("owners"))
                except Error as e:
                    con.rollback(); flash("Owner could not be added. Email or phone may already exist. "+str(e),"error")
        cur.execute("SELECT owner_id,full_name,email,phone,address,created_at FROM owners ORDER BY owner_id DESC")
        return render_template("owners.html", owners=cur.fetchall())
    finally: cur.close(); con.close()

@app.route("/owners/delete/<int:id>", methods=["POST"])
def delete_owner(id):
    con=get_db_connection(); cur=con.cursor()
    try:
        cur.execute("DELETE FROM owners WHERE owner_id=%s",(id,)); con.commit(); flash("Owner deleted.","success")
    except Error as e: con.rollback(); flash("Cannot delete owner with linked records. "+str(e),"error")
    finally: cur.close(); con.close()
    return redirect(url_for("owners"))

@app.route("/vehicles", methods=["GET","POST"])
def vehicles():
    con=get_db_connection()
    if con is None: return page_error("MySQL connection failed.")
    cur=con.cursor(dictionary=True)
    try:
        if request.method=="POST":
            vals=(request.form.get("owner_id"),request.form.get("vehicle_number","").strip().upper(),
                  request.form.get("vehicle_type"),request.form.get("model","").strip() or None)
            try:
                cur.execute("INSERT INTO vehicles(owner_id,vehicle_number,vehicle_type,model) VALUES(%s,%s,%s,%s)",vals)
                con.commit(); flash("Vehicle registered.","success"); return redirect(url_for("vehicles"))
            except Error as e: con.rollback(); flash("Vehicle registration failed: "+str(e),"error")
        cur.execute("SELECT owner_id,full_name FROM owners ORDER BY full_name"); owner_rows=cur.fetchall()
        cur.execute("""SELECT v.vehicle_id,v.vehicle_number,v.vehicle_type,v.model,o.full_name
          FROM vehicles v JOIN owners o ON v.owner_id=o.owner_id ORDER BY v.vehicle_id DESC""")
        return render_template("vehicles.html", owners=owner_rows, vehicles=cur.fetchall())
    finally: cur.close(); con.close()

@app.route("/rfid-cards", methods=["GET","POST"])
def rfid_cards():
    con=get_db_connection()
    if con is None: return page_error("MySQL connection failed.")
    cur=con.cursor(dictionary=True)
    try:
        if request.method=="POST":
            action=request.form.get("action")
            try:
                if action=="issue":
                    cur.execute("INSERT INTO rfid_cards(vehicle_id,rfid_uid,balance,card_status) VALUES(%s,%s,%s,'ACTIVE')",
                      (request.form.get("vehicle_id"),request.form.get("rfid_uid","").strip().upper(),request.form.get("balance","0")))
                elif action=="recharge":
                    amount=float(request.form.get("amount","0"))
                    if amount<=0: raise ValueError("Recharge amount must be positive.")
                    cid=request.form.get("card_id")
                    cur.execute("UPDATE rfid_cards SET balance=balance+%s WHERE card_id=%s AND card_status='ACTIVE'",(amount,cid))
                    if cur.rowcount:
                        cur.execute("INSERT INTO recharges(card_id,recharge_amount,payment_mode) VALUES(%s,%s,%s)",(cid,amount,request.form.get("payment_mode","ONLINE")))
                    else: raise ValueError("Card not found or inactive.")
                elif action=="toggle":
                    cur.execute("UPDATE rfid_cards SET card_status=IF(card_status='ACTIVE','BLOCKED','ACTIVE') WHERE card_id=%s",(request.form.get("card_id"),))
                con.commit(); flash("Card operation completed.","success"); return redirect(url_for("rfid_cards"))
            except (Error,ValueError) as e: con.rollback(); flash("Card operation failed: "+str(e),"error")
        cur.execute("""SELECT v.vehicle_id,v.vehicle_number,o.full_name FROM vehicles v JOIN owners o ON v.owner_id=o.owner_id
          WHERE v.vehicle_id NOT IN (SELECT vehicle_id FROM rfid_cards) ORDER BY v.vehicle_number"""); unissued=cur.fetchall()
        cur.execute("""SELECT c.card_id,c.rfid_uid,c.balance,c.card_status,v.vehicle_number,o.full_name
          FROM rfid_cards c JOIN vehicles v ON c.vehicle_id=v.vehicle_id JOIN owners o ON v.owner_id=o.owner_id ORDER BY c.card_id DESC""")
        return render_template("rfid_cards.html",vehicles=unissued,cards=cur.fetchall())
    finally: cur.close(); con.close()

@app.route("/toll-scan", methods=["GET","POST"])
def toll_scan():
    con=get_db_connection()
    if con is None: return page_error("MySQL connection failed.")
    cur=con.cursor(dictionary=True); result=None
    try:
        cur.execute("SELECT gate_id,gate_name FROM toll_gates WHERE gate_status='ACTIVE' ORDER BY gate_name"); gates=cur.fetchall()
        if request.method=="POST":
            uid=request.form.get("rfid_uid","").strip().upper(); gate=request.form.get("gate_id")
            cur.execute("""SELECT c.card_id,c.rfid_uid,c.balance,c.card_status,v.vehicle_id,v.vehicle_number,v.vehicle_type,o.full_name
              FROM rfid_cards c JOIN vehicles v ON c.vehicle_id=v.vehicle_id JOIN owners o ON v.owner_id=o.owner_id WHERE c.rfid_uid=%s""",(uid,))
            card=cur.fetchone()
            if not card: result={"status":"FAILED","message":"RFID card not found."}
            elif card["card_status"]!="ACTIVE": result={"status":"FAILED","message":"RFID card is blocked or expired."}
            else:
                cur.execute("SELECT toll_amount FROM toll_rates WHERE gate_id=%s AND vehicle_type=%s",(gate,card["vehicle_type"]))
                rate=cur.fetchone()
                if not rate: result={"status":"FAILED","message":"No rate configured for this gate and vehicle type."}
                else:
                    fee=rate["toll_amount"]; ok=float(card["balance"])>=float(fee)
                    if ok: cur.execute("UPDATE rfid_cards SET balance=balance-%s WHERE card_id=%s",(fee,card["card_id"]))
                    cur.execute("INSERT INTO toll_transactions(card_id,vehicle_id,gate_id,toll_amount,payment_status) VALUES(%s,%s,%s,%s,%s)",
                      (card["card_id"],card["vehicle_id"],gate,fee,"SUCCESS" if ok else "FAILED"))
                    con.commit()
                    result={"status":"SUCCESS" if ok else "FAILED","message":"Toll payment successful." if ok else "Insufficient card balance.",
                      "vehicle":card["vehicle_number"],"owner":card["full_name"],"fee":fee,"balance":float(card["balance"])-float(fee) if ok else card["balance"]}
        return render_template("toll_scan.html",gates=gates,result=result)
    except Error as e: con.rollback(); return page_error("Toll scan error: "+str(e))
    finally: cur.close(); con.close()

@app.route("/transactions")
def transactions():
    con=get_db_connection()
    if con is None: return page_error("MySQL connection failed.")
    cur=con.cursor(dictionary=True)
    try:
        status=request.args.get("status","")
        sql="""SELECT tt.transaction_id,tt.transaction_time,tt.toll_amount,tt.payment_status,
          v.vehicle_number,v.vehicle_type,o.full_name,tg.gate_name,c.rfid_uid
          FROM toll_transactions tt JOIN vehicles v ON tt.vehicle_id=v.vehicle_id
          JOIN owners o ON v.owner_id=o.owner_id JOIN toll_gates tg ON tt.gate_id=tg.gate_id
          JOIN rfid_cards c ON tt.card_id=c.card_id"""
        if status in ("SUCCESS","FAILED"): cur.execute(sql+" WHERE tt.payment_status=%s ORDER BY tt.transaction_time DESC",(status,))
        else: cur.execute(sql+" ORDER BY tt.transaction_time DESC")
        return render_template("transactions.html",transactions=cur.fetchall(),selected_status=status)
    finally: cur.close(); con.close()

@app.route("/reports")
def reports():
    con=get_db_connection()
    if con is None: return page_error("MySQL connection failed.")
    cur=con.cursor(dictionary=True)
    try:
        cur.execute("""SELECT g.gate_name,COUNT(t.transaction_id) transaction_count,
          COALESCE(SUM(CASE WHEN t.payment_status='SUCCESS' THEN t.toll_amount ELSE 0 END),0) collection
          FROM toll_gates g LEFT JOIN toll_transactions t ON g.gate_id=t.gate_id GROUP BY g.gate_id,g.gate_name ORDER BY collection DESC""")
        by_gate=cur.fetchall()
        cur.execute("""SELECT v.vehicle_type,COUNT(t.transaction_id) transaction_count,
          COALESCE(SUM(CASE WHEN t.payment_status='SUCCESS' THEN t.toll_amount ELSE 0 END),0) collection
          FROM vehicles v LEFT JOIN toll_transactions t ON v.vehicle_id=t.vehicle_id GROUP BY v.vehicle_type ORDER BY collection DESC""")
        by_type=cur.fetchall()
        cur.execute("""SELECT DATE(transaction_time) report_date,COUNT(*) transaction_count,
          COALESCE(SUM(CASE WHEN payment_status='SUCCESS' THEN toll_amount ELSE 0 END),0) collection
          FROM toll_transactions GROUP BY DATE(transaction_time) ORDER BY report_date DESC LIMIT 14""")
        daily=cur.fetchall()
        cur.execute("SELECT COALESCE(SUM(toll_amount),0) total FROM toll_transactions WHERE payment_status='SUCCESS'")
        total=cur.fetchone()["total"]
        return render_template("reports.html",gate_reports=by_gate,type_reports=by_type,daily_reports=daily,report_total=total)
    finally: cur.close(); con.close()

@app.route("/module")
def module(): return render_template("module.html")

@app.route("/login", methods=["GET","POST"])
def login():
    # Login page is included as a UI. For direct website opening, the dashboard remains at /.
    if request.method=="POST": flash("Login authentication can be connected to your admins table when required.","warning")
    return render_template("login.html")

@app.route("/logout")
def logout(): return redirect(url_for("dashboard"))

if __name__=="__main__":
    Timer(1,lambda:webbrowser.open("http://127.0.0.1:5000")).start()
    app.run(debug=True,use_reloader=False)
