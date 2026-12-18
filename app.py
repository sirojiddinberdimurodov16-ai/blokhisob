from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify

import auth
from database import init_db
from web_stats import get_dashboard_stats
import workers
import orders
import materials
import production
import trips
import reports
import day_loading
from datetime import date, timedelta

app = Flask(__name__)
app.secret_key = "blokhisob_secret_key_2026"

from datetime import timedelta
app.permanent_session_lifetime = timedelta(hours=8)

@app.before_request
def check_session_valid():
    """Session ichida user bo'lsa, bazada haqiqatan mavjudligini tekshir."""
    from flask import request as _req
    if "user" in session:
        from database import db as _db
        try:
            with _db() as conn:
                row = conn.execute(
                    "SELECT id FROM users WHERE id = ?", (session["user"]["id"],)
                ).fetchone()
            if row is None:
                session.clear()
        except Exception:
            session.clear()


def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("index"))
        return f(*args, **kwargs)
    return decorated


# ── AUTH ──────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    if "user" in session:
        return redirect(url_for("dashboard"))
    return render_template("login.html")


@app.route("/login", methods=["POST"])
def login():
    username = request.form.get("username", "")
    password = request.form.get("password", "")
    user = auth.login(username, password)
    if user is None:
        flash("Login yoki parol noto'g'ri.")
        return redirect(url_for("index"))
    session["user"] = user
    return redirect(url_for("dashboard"))


@app.route("/register", methods=["POST"])
def register():
    username  = request.form.get("username", "")
    zavod_nomi = request.form.get("zavod_nomi", "")
    password  = request.form.get("password", "")
    password2 = request.form.get("password2", "")
    if password != password2:
        flash("Parollar bir xil emas.")
        return redirect(url_for("index"))
    ok, message = auth.register(username, zavod_nomi, password)
    flash(message)
    return redirect(url_for("index"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


# ── DASHBOARD ─────────────────────────────────────────────────────────────────

@app.route("/dashboard")
@login_required
def dashboard():
    user  = session["user"]
    stats = get_dashboard_stats(user["id"])
    monthly = get_monthly_stats(user["id"])
    return render_template("dashboard.html", user=user, stats=stats, monthly=monthly)


def get_monthly_stats(user_id):
    """So'nggi 6 oylik ishlab chiqarish va buyurtma statistikasi + bashorat."""
    from database import db
    import json
    from datetime import date as _date

    today = _date.today()
    result = []

    for i in range(5, -1, -1):
        # Har bir oy uchun bosh va oxir sanani hisoblaymiz
        month = today.month - i
        year  = today.year
        while month <= 0:
            month += 12
            year  -= 1

        m_start = f"{year}-{month:02d}-01"
        # Oyning oxirgi kuni
        import calendar
        last_day = calendar.monthrange(year, month)[1]
        m_end = f"{year}-{month:02d}-{last_day:02d}"

        OY_NOMLARI = ["Yan","Fev","Mar","Apr","May","Iyn","Iyl","Avg","Sen","Okt","Noy","Dek"]

        with db() as conn:
            prod = conn.execute(
                "SELECT COALESCE(SUM(q),0) AS qty FROM ("
                "SELECT MAX(quantity) AS q FROM production "
                "WHERE user_id=? AND work_date BETWEEN ? AND ? "
                "GROUP BY work_date, COALESCE(batch_id,-id))",
                (user_id, m_start, m_end)
            ).fetchone()["qty"]

            ord_count = conn.execute(
                "SELECT COUNT(*) AS n FROM orders "
                "WHERE user_id=? AND created_at BETWEEN ? AND ?",
                (user_id, m_start+" 00:00:00", m_end+" 23:59:59")
            ).fetchone()["n"]

            pay_sum = conn.execute(
                "SELECT COALESCE(SUM(amount),0) AS s FROM payments "
                "WHERE user_id=? AND pay_date BETWEEN ? AND ?",
                (user_id, m_start, m_end)
            ).fetchone()["s"]

        result.append({
            "label": OY_NOMLARI[month-1],
            "year": year,
            "month": month,
            "production": int(prod),
            "orders": int(ord_count),
            "revenue": float(pay_sum),
        })

    # Bashorat: oxirgi 3 oy o'rtachasiga asoslangan chiziqli trend
    prods = [r["production"] for r in result]
    if len(prods) >= 3 and any(p > 0 for p in prods):
        last3 = prods[-3:]
        # Trend koeffitsienti
        avg   = sum(last3) / 3
        trend = (last3[-1] - last3[0]) / 2 if last3[0] != last3[-1] else 0
        forecast = max(0, int(avg + trend))
    else:
        forecast = 0

    next_month = today.month + 1
    next_year  = today.year
    if next_month > 12:
        next_month = 1
        next_year += 1
    OY_NOMLARI2 = ["Yan","Fev","Mar","Apr","May","Iyn","Iyl","Avg","Sen","Okt","Noy","Dek"]

    return {
        "months": result,
        "forecast": forecast,
        "forecast_label": f"{OY_NOMLARI2[next_month-1]} {next_year}",
    }


# ── ISHCHILAR ─────────────────────────────────────────────────────────────────

@app.route("/ishchilar")
@login_required
def ishchilar():
    user = session["user"]
    items = workers.list_workers(user["id"])
    return render_template("ishchilar.html", user=user, workers=items)


@app.route("/ishchilar/qoshish", methods=["POST"])
@login_required
def ishchi_qoshish():
    user = session["user"]
    ok, msg = workers.add_worker(
        user["id"],
        request.form.get("full_name", ""),
        request.form.get("phone", ""),
        request.form.get("position", ""),
        request.form.get("rate", ""),
        request.form.get("hire_date", date.today().isoformat()),
    )
    flash(msg)
    return redirect(url_for("ishchilar"))


@app.route("/ishchilar/faollik/<int:worker_id>/<int:active>", methods=["POST"])
@login_required
def ishchi_faollik(worker_id, active):
    user = session["user"]
    workers.set_active(user["id"], worker_id, bool(active))
    return redirect(url_for("ishchilar"))


# ── ISHLAB CHIQARISH ──────────────────────────────────────────────────────────

@app.route("/ishlab-chiqarish")
@login_required
def ishlab_chiqarish():
    from datetime import datetime as _dt, timedelta as _td
    user = session["user"]
    today_str = request.args.get("sana", date.today().isoformat())
    try:
        today_date = _dt.strptime(today_str, "%Y-%m-%d").date()
    except ValueError:
        today_date = date.today()
    today_str = today_date.isoformat()
    prev_day  = (today_date - _td(days=1)).isoformat()
    next_day  = (today_date + _td(days=1)).isoformat()

    aktiv = production.active_workers(user["id"])
    narx  = production.get_price(user["id"])
    ortish_narx = day_loading.get_default_rate(user["id"])
    groups, total_qty, total_amount = production.list_day(user["id"], today_str)
    load = day_loading.get_day(user["id"], today_str)
    return render_template(
        "ishlab_chiqarish.html",
        user=user, today=today_str,
        prev_day=prev_day, next_day=next_day,
        workers=aktiv, narx=narx, ortish_narx=ortish_narx,
        groups=groups, total_qty=total_qty, total_amount=total_amount,
        load=load,
    )


@app.route("/ishlab-chiqarish/narx", methods=["POST"])
@login_required
def production_narx():
    user = session["user"]
    sana = request.form.get("sana", date.today().isoformat())
    ok, msg = production.set_price(user["id"], request.form.get("narx", ""))
    flash(msg)
    return redirect(url_for("ishlab_chiqarish", sana=sana))


@app.route("/ishlab-chiqarish/ortish-narx", methods=["POST"])
@login_required
def production_ortish_narx():
    user = session["user"]
    sana = request.form.get("sana", date.today().isoformat())
    ok, msg = day_loading.set_default_rate(user["id"], request.form.get("ortish_narx", ""))
    flash(msg)
    return redirect(url_for("ishlab_chiqarish", sana=sana))


@app.route("/ishlab-chiqarish/qoshish", methods=["POST"])
@login_required
def production_qoshish():
    user = session["user"]
    sana = request.form.get("sana", date.today().isoformat())
    chosen = request.form.getlist("ishchilar")
    chosen = [int(i) for i in chosen]
    ok, msg = production.add_team_record(
        user["id"], chosen, sana, request.form.get("qty", "")
    )
    flash(msg)
    return redirect(url_for("ishlab_chiqarish", sana=sana))


@app.route("/ishlab-chiqarish/ortish", methods=["POST"])
@login_required
def production_ortish():
    user = session["user"]
    sana = request.form.get("sana", date.today().isoformat())
    chosen = request.form.getlist("ortish_ishchilar")
    chosen = [int(i) for i in chosen]
    rate = day_loading.get_default_rate(user["id"])
    ok, msg = day_loading.set_loaded(
        user["id"], sana, request.form.get("ortildi", ""), str(rate), chosen
    )
    flash(msg)
    return redirect(url_for("ishlab_chiqarish", sana=sana))


@app.route("/ishlab-chiqarish/ochirish/<bkey>", methods=["POST"])
@login_required
def production_ochirish(bkey):
    user = session["user"]
    sana = request.form.get("sana", date.today().isoformat())
    production.delete_batch(user["id"], bkey)
    return redirect(url_for("ishlab_chiqarish", sana=sana))


# ── XOM ASHYO ─────────────────────────────────────────────────────────────────

@app.route("/xom-ashyo")
@login_required
def xom_ashyo():
    user  = session["user"]
    items = materials.list_materials(user["id"])
    return render_template("xom_ashyo.html", user=user, materials=items, units=materials.UNITS)


@app.route("/xom-ashyo/qoshish", methods=["POST"])
@login_required
def material_qoshish():
    user = session["user"]
    ok, msg = materials.add_material(
        user["id"],
        request.form.get("name", ""),
        request.form.get("unit", ""),
        request.form.get("min_qty", ""),
    )
    flash(msg)
    return redirect(url_for("xom_ashyo"))


@app.route("/xom-ashyo/harakatlar", methods=["POST"])
@login_required
def material_harakat():
    user = session["user"]
    ok, msg = materials.add_move(
        user["id"],
        request.form.get("material_id"),
        request.form.get("kind", "in"),
        request.form.get("qty", ""),
        request.form.get("price", ""),
        request.form.get("note", ""),
        request.form.get("move_date", date.today().isoformat()),
    )
    flash(msg)
    return redirect(url_for("xom_ashyo"))


@app.route("/xom-ashyo/ochirish/<int:material_id>", methods=["POST"])
@login_required
def material_ochirish(material_id):
    user = session["user"]
    materials.delete_material(user["id"], material_id)
    return redirect(url_for("xom_ashyo"))


# ── BUYURTMALAR ───────────────────────────────────────────────────────────────

@app.route("/buyurtmalar")
@login_required
def buyurtmalar():
    user  = session["user"]
    items = orders.list_orders(user["id"])
    total_debt = sum(o["debt"] for o in items if o["status"] != "Yetkazildi" and o["debt"] > 0)
    return render_template(
        "buyurtmalar.html",
        user=user, orders=items,
        products=orders.PRODUCTS,
        statuses=orders.STATUSES,
        total_debt=total_debt,
    )


@app.route("/buyurtmalar/qoshish", methods=["POST"])
@login_required
def buyurtma_qoshish():
    user = session["user"]
    products_list = request.form.getlist("product")
    qtys          = request.form.getlist("qty")
    prices        = request.form.getlist("price")
    draft = []
    for p, q, pr in zip(products_list, qtys, prices):
        ok, result = orders.parse_item(p, q, pr)
        if ok:
            draft.append(result)
    ok, msg = orders.add_order(
        user["id"],
        request.form.get("customer", ""),
        request.form.get("phone", ""),
        draft,
        request.form.get("deposit", ""),
        request.form.get("ready_date", (date.today() + timedelta(days=3)).isoformat()),
    )
    flash(msg)
    return redirect(url_for("buyurtmalar"))


@app.route("/buyurtmalar/status/<int:order_id>", methods=["POST"])
@login_required
def buyurtma_status(order_id):
    user = session["user"]
    orders.set_status(user["id"], order_id, request.form.get("status", ""))
    return redirect(url_for("buyurtmalar"))


@app.route("/buyurtmalar/tolov/<int:order_id>", methods=["POST"])
@login_required
def buyurtma_tolov(order_id):
    user = session["user"]
    kind = request.form.get("kind", "pay")
    if kind == "full":
        ok, msg = orders.settle(user["id"], order_id)
    else:
        ok, msg = orders.add_payment(user["id"], order_id, request.form.get("amount", ""))
    flash(msg)
    return redirect(url_for("buyurtmalar"))


@app.route("/buyurtmalar/ochirish/<int:order_id>", methods=["POST"])
@login_required
def buyurtma_ochirish(order_id):
    user = session["user"]
    orders.delete_order(user["id"], order_id)
    return redirect(url_for("buyurtmalar"))


# ── REYSLAR ───────────────────────────────────────────────────────────────────

@app.route("/reyslar")
@login_required
def reyslar():
    user = session["user"]
    items    = trips.list_trips(user["id"])
    progress = trips.order_progress(user["id"])
    aktiv_w  = production.active_workers(user["id"])
    rates    = trips.get_load_rates(user["id"])
    return render_template(
        "reyslar.html",
        user=user, trips=items,
        progress=progress,
        workers=aktiv_w,
        products=trips.PRODUCTS,
        rates=rates,
    )


@app.route("/reyslar/narxlar", methods=["POST"])
@login_required
def reys_narxlar():
    user = session["user"]
    rate_dict = {p: request.form.get(f"rate_{i}", "") for i, p in enumerate(trips.PRODUCTS)}
    ok, msg = trips.set_load_rates(user["id"], rate_dict)
    return redirect(url_for("reyslar"))


@app.route("/reyslar/qoshish", methods=["POST"])
@login_required
def reys_qoshish():
    user = session["user"]
    order_id_str = request.form.get("order_id", "")
    order_id = int(order_id_str) if order_id_str.isdigit() else None
    chosen = [int(i) for i in request.form.getlist("ishchilar")]
    qty_dict  = {p: request.form.get(f"qty_{i}", "")  for i, p in list(enumerate(trips.PRODUCTS))}
    rate_dict = {p: request.form.get(f"rrate_{i}", "") for i, p in list(enumerate(trips.PRODUCTS))}
    ok, msg = trips.add_trip(
        user["id"], order_id,
        request.form.get("trip_date", date.today().isoformat()),
        request.form.get("driver", ""),
        qty_dict, rate_dict, chosen,
    )
    flash(msg)
    return redirect(url_for("reyslar"))


@app.route("/reyslar/yetkazildi/<int:trip_id>", methods=["POST"])
@login_required
def reys_yetkazildi(trip_id):
    user = session["user"]
    val = int(request.form.get("delivered", 0))
    trips.set_delivered(user["id"], trip_id, bool(val))
    return redirect(url_for("reyslar"))


@app.route("/reyslar/ochirish/<int:trip_id>", methods=["POST"])
@login_required
def reys_ochirish(trip_id):
    user = session["user"]
    trips.delete_trip(user["id"], trip_id)
    return redirect(url_for("reyslar"))


# ── HISOBOTLAR ────────────────────────────────────────────────────────────────

@app.route("/hisobotlar")
@login_required
def hisobotlar():
    user = session["user"]
    saved = reports.get_pay_weekday(user["id"])
    pay_weekday = saved if saved is not None else 6
    end_str = request.args.get("end", "")
    if end_str:
        from datetime import datetime as dt
        try:
            end = dt.strptime(end_str, "%Y-%m-%d").date()
        except ValueError:
            end = reports.period_end(pay_weekday)
    else:
        end = reports.period_end(pay_weekday)

    shift = int(request.args.get("shift", 0))
    end += timedelta(days=shift * 7)

    start, rows, totals = reports.weekly_report(user["id"], end)
    return render_template(
        "hisobotlar.html",
        user=user,
        weekdays=reports.WEEKDAYS,
        pay_weekday=pay_weekday,
        start=start, end=end,
        rows=rows, totals=totals,
        saved=saved,
    )


@app.route("/hisobotlar/kun-saqlash", methods=["POST"])
@login_required
def hisobot_kun():
    user = session["user"]
    ok, msg = reports.set_pay_weekday(user["id"], request.form.get("weekday", ""))
    flash(msg)
    return redirect(url_for("hisobotlar"))


# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=False)
