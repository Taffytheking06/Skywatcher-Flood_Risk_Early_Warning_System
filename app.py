
from flask import (
    Flask, render_template, request,
    redirect, url_for, flash
)
from database import get_db_connection
import psycopg2.extras

app = Flask(__name__)
app.secret_key = "change-this-to-a-private-random-secret"


# ==========================================
# DASHBOARD
# ==========================================

@app.route("/")
def dashboard():

    connection = get_db_connection()

    if connection is None:
        return "Database connection failed."

    try:
        cursor = connection.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor
        )

        cursor.execute("SELECT COUNT(*) AS total FROM citizens")
        total_citizens = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM locations")
        total_locations = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM alerts")
        total_alerts = cursor.fetchone()["total"]

        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM alerts
            WHERE risk_level = 'Critical'
        """)
        critical_alerts = cursor.fetchone()["total"]

        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM alerts
            WHERE risk_level = 'High'
        """)
        high_alerts = cursor.fetchone()["total"]

        cursor.execute("""
            SELECT
                a.alert_id,
                a.risk_level,
                a.alert_message,
                a.created_at,
                l.state,
                l.district,
                l.city_or_village,
                l.area_name
            FROM alerts a
            JOIN locations l
                ON a.location_id = l.location_id
            ORDER BY a.created_at DESC
            LIMIT 8
        """)
        recent_alerts = cursor.fetchall()

        cursor.execute("""
            SELECT risk_level, COUNT(*) AS total
            FROM alerts
            GROUP BY risk_level
        """)
        risk_results = cursor.fetchall()

        risk_distribution = {
            "Low": 0,
            "Moderate": 0,
            "High": 0,
            "Critical": 0
        }

        for result in risk_results:
            risk_distribution[result["risk_level"]] = result["total"]

        cursor.close()

        return render_template(
            "dashboard.html",
            total_citizens=total_citizens,
            total_locations=total_locations,
            total_alerts=total_alerts,
            critical_alerts=critical_alerts,
            high_alerts=high_alerts,
            recent_alerts=recent_alerts,
            risk_distribution=risk_distribution
        )

    except Exception as error:
        print("DASHBOARD ERROR:", repr(error))
        return "Could not load the dashboard."

    finally:
        connection.close()


# ==========================================
# VIEW AND SEARCH CITIZENS
# ==========================================

@app.route("/citizens")
def citizens():

    search = request.args.get("search", "").strip()

    connection = get_db_connection()

    if connection is None:
        return "Database connection failed."

    try:
        cursor = connection.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor
        )

        if search:
            cursor.execute("""
                SELECT *
                FROM citizens
                WHERE full_name ILIKE %s
                   OR phone_number ILIKE %s
                   OR email ILIKE %s
                ORDER BY citizen_id DESC
            """, (
                f"%{search}%",
                f"%{search}%",
                f"%{search}%"
            ))
        else:
            cursor.execute("""
                SELECT *
                FROM citizens
                ORDER BY citizen_id DESC
            """)

        citizen_records = cursor.fetchall()
        cursor.close()

        return render_template(
            "citizens.html",
            citizens=citizen_records,
            search=search
        )

    except Exception as error:
        print("CITIZENS ERROR:", repr(error))
        return "Could not load citizen records."

    finally:
        connection.close()


# ==========================================
# REGISTER A NEW CITIZEN
# ==========================================

@app.route("/citizens/add", methods=["GET", "POST"])
def add_citizen():

    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()
        phone_number = request.form.get("phone_number", "").strip()
        email = request.form.get("email", "").strip() or None
        gender = request.form.get("gender", "").strip() or None

        if not full_name or not phone_number:
            flash("Full name and phone number are required.", "error")
            return redirect(url_for("add_citizen"))

        connection = get_db_connection()

        if connection is None:
            flash("Database connection failed.", "error")
            return redirect(url_for("add_citizen"))

        try:
            cursor = connection.cursor()

            cursor.execute("""
                INSERT INTO citizens
                    (full_name, phone_number, email, gender)
                VALUES (%s, %s, %s, %s)
            """, (full_name, phone_number, email, gender))

            connection.commit()
            flash("Citizen registered successfully!", "success")

            cursor.close()
            return redirect(url_for("citizens"))

        except Exception as error:
            connection.rollback()
            print("REGISTRATION ERROR:", repr(error))
            flash("Could not register citizen. Check the entered details.", "error")
            return redirect(url_for("add_citizen"))

        finally:
            connection.close()

    return render_template(
        "citizen_form.html",
        citizen=None,
        form_title="Register New Citizen"
    )


# ==========================================
# EDIT CITIZEN INFORMATION
# ==========================================

@app.route("/citizens/edit/<int:citizen_id>", methods=["GET", "POST"])
def edit_citizen(citizen_id):

    connection = get_db_connection()

    if connection is None:
        return "Database connection failed."

    try:
        cursor = connection.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor
        )

        if request.method == "POST":

            full_name = request.form.get("full_name", "").strip()
            phone_number = request.form.get("phone_number", "").strip()
            email = request.form.get("email", "").strip() or None
            gender = request.form.get("gender", "").strip() or None
            status = request.form.get("status", "Active")

            if not full_name or not phone_number:
                flash("Full name and phone number are required.", "error")
                return redirect(
                    url_for("edit_citizen", citizen_id=citizen_id)
                )

            if status not in ("Active", "Inactive"):
                flash("Invalid account status.", "error")
                return redirect(
                    url_for("edit_citizen", citizen_id=citizen_id)
                )

            cursor.execute("""
                UPDATE citizens
                SET full_name = %s,
                    phone_number = %s,
                    email = %s,
                    gender = %s,
                    status = %s
                WHERE citizen_id = %s
            """, (
                full_name,
                phone_number,
                email,
                gender,
                status,
                citizen_id
            ))

            if cursor.rowcount == 0:
                connection.rollback()
                flash("Citizen record was not found.", "error")
                return redirect(url_for("citizens"))

            connection.commit()
            flash("Citizen information updated successfully!", "success")
            return redirect(url_for("citizens"))

        cursor.execute("""
            SELECT *
            FROM citizens
            WHERE citizen_id = %s
        """, (citizen_id,))

        citizen = cursor.fetchone()

        if citizen is None:
            flash("Citizen record was not found.", "error")
            return redirect(url_for("citizens"))

        return render_template(
            "citizen_form.html",
            citizen=citizen,
            form_title="Edit Citizen Information"
        )

    except Exception as error:
        connection.rollback()
        print("EDIT CITIZEN ERROR:", repr(error))
        flash("Could not process the citizen record.", "error")
        return redirect(url_for("citizens"))

    finally:
        cursor.close()
        connection.close()


# ==========================================
# DEACTIVATE CITIZEN
# ==========================================

@app.route("/citizens/deactivate/<int:citizen_id>", methods=["POST"])
def deactivate_citizen(citizen_id):

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("citizens"))

    try:
        cursor = connection.cursor()

        cursor.execute("""
            UPDATE citizens
            SET status = 'Inactive'
            WHERE citizen_id = %s
        """, (citizen_id,))

        if cursor.rowcount == 0:
            connection.rollback()
            flash("Citizen record was not found.", "error")
        else:
            connection.commit()
            flash("Citizen account deactivated.", "success")

        cursor.close()

    except Exception as error:
        connection.rollback()
        print("DEACTIVATION ERROR:", repr(error))
        flash("Could not deactivate the citizen.", "error")

    finally:
        connection.close()

    return redirect(url_for("citizens"))


if __name__ == "__main__":
    app.run(debug=True)
