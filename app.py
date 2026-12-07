import math
from flood_prediction import predict_flood_risk
import os
from decimal import Decimal, InvalidOperation

import psycopg2.extras
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash
)

from database import get_db_connection


# ==========================================
# FLASK CONFIGURATION
# ==========================================

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "change-this-secret-key")


# ==========================================
# DASHBOARD
# ==========================================

@app.route("/")
def dashboard():
    connection = get_db_connection()

    if connection is None:
        flash("Could not connect to the database.", "error")
        return render_template(
            "dashboard.html",
            total_citizens=0,
            total_locations=0,
            total_alerts=0,
            critical_alerts=0,
            high_alerts=0,
            recent_alerts=[],
            risk_distribution=[]
        )

    cursor = connection.cursor(
        cursor_factory=psycopg2.extras.RealDictCursor
    )

    try:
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
            SELECT
                risk_level,
                COUNT(*) AS total
            FROM alerts
            GROUP BY risk_level
        """)
        risk_distribution = cursor.fetchall()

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
        flash("An error occurred while loading the dashboard.", "error")
        return redirect(url_for("dashboard"))

    finally:
        cursor.close()
        connection.close()


# ==========================================
# CITIZEN MANAGEMENT
# ==========================================

@app.route("/citizens")
def citizens():
    search = request.args.get("search", "").strip()

    connection = get_db_connection()

    if connection is None:
        flash("Could not connect to the database.", "error")
        return redirect(url_for("dashboard"))

    cursor = connection.cursor(
        cursor_factory=psycopg2.extras.RealDictCursor
    )

    try:
        query = """
            SELECT *
            FROM citizens
        """

        params = []

        if search:
            query += """
                WHERE full_name ILIKE %s
                   OR phone_number ILIKE %s
                   OR email ILIKE %s
            """
            search_term = f"%{search}%"
            params = [search_term, search_term, search_term]

        query += " ORDER BY citizen_id DESC"

        cursor.execute(query, params)
        citizen_records = cursor.fetchall()

        return render_template(
            "citizens.html",
            citizens=citizen_records,
            search=search
        )

    except Exception as error:
        print("CITIZENS ERROR:", repr(error))
        flash("Could not load citizens.", "error")
        return redirect(url_for("dashboard"))

    finally:
        cursor.close()
        connection.close()


@app.route("/citizens/add", methods=["GET", "POST"])
def add_citizen():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        phone_number = request.form.get("phone_number", "").strip()
        email = request.form.get("email", "").strip()
        gender = request.form.get("gender", "").strip()

        if not full_name or not phone_number:
            flash("Full name and phone number are required.", "error")
            return render_template("citizen_form.html", citizen=None)

        connection = get_db_connection()

        if connection is None:
            flash("Could not connect to the database.", "error")
            return redirect(url_for("citizens"))

        cursor = connection.cursor()

        try:
            cursor.execute("""
                INSERT INTO citizens
                    (full_name, phone_number, email, gender)
                VALUES (%s, %s, %s, %s)
            """, (
                full_name,
                phone_number,
                email or None,
                gender or None
            ))

            connection.commit()
            flash("Citizen registered successfully!", "success")

            return redirect(url_for("citizens"))

        except Exception as error:
            connection.rollback()
            print("ADD CITIZEN ERROR:", repr(error))
            flash("Could not register citizen.", "error")
            return redirect(url_for("add_citizen"))

        finally:
            cursor.close()
            connection.close()

    return render_template("citizen_form.html", citizen=None)


@app.route(
    "/citizens/edit/<int:citizen_id>",
    methods=["GET", "POST"]
)
def edit_citizen(citizen_id):
    connection = get_db_connection()

    if connection is None:
        flash("Could not connect to the database.", "error")
        return redirect(url_for("citizens"))

    cursor = connection.cursor(
        cursor_factory=psycopg2.extras.RealDictCursor
    )

    try:
        if request.method == "POST":
            full_name = request.form.get("full_name", "").strip()
            phone_number = request.form.get("phone_number", "").strip()
            email = request.form.get("email", "").strip()
            gender = request.form.get("gender", "").strip()
            status = request.form.get("status", "Active").strip()

            if not full_name or not phone_number:
                flash("Full name and phone number are required.", "error")
                return redirect(
                    url_for("edit_citizen", citizen_id=citizen_id)
                )

            if status not in ["Active", "Inactive"]:
                flash("Invalid citizen status.", "error")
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
                email or None,
                gender or None,
                status,
                citizen_id
            ))

            if cursor.rowcount == 0:
                connection.rollback()
                flash("Citizen not found.", "error")
            else:
                connection.commit()
                flash("Citizen updated successfully!", "success")

            return redirect(url_for("citizens"))

        cursor.execute("""
            SELECT *
            FROM citizens
            WHERE citizen_id = %s
        """, (citizen_id,))

        citizen = cursor.fetchone()

        if not citizen:
            flash("Citizen not found.", "error")
            return redirect(url_for("citizens"))

        return render_template(
            "citizen_form.html",
            citizen=citizen
        )

    except Exception as error:
        connection.rollback()
        print("EDIT CITIZEN ERROR:", repr(error))
        flash("Could not update citizen.", "error")
        return redirect(url_for("citizens"))

    finally:
        cursor.close()
        connection.close()


@app.route(
    "/citizens/deactivate/<int:citizen_id>",
    methods=["POST"]
)
def deactivate_citizen(citizen_id):
    connection = get_db_connection()

    if connection is None:
        flash("Could not connect to the database.", "error")
        return redirect(url_for("citizens"))

    cursor = connection.cursor()

    try:
        cursor.execute("""
            UPDATE citizens
            SET status = 'Inactive'
            WHERE citizen_id = %s
        """, (citizen_id,))

        if cursor.rowcount == 0:
            connection.rollback()
            flash("Citizen not found.", "error")
        else:
            connection.commit()
            flash("Citizen deactivated successfully.", "success")

    except Exception as error:
        connection.rollback()
        print("DEACTIVATE CITIZEN ERROR:", repr(error))
        flash("Could not deactivate citizen.", "error")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("citizens"))


# ==========================================
# LOCATION MANAGEMENT
# ==========================================

def parse_coordinate(value, minimum, maximum):
    """Validate latitude or longitude."""

    if not value or not value.strip():
        return None

    try:
        coordinate = Decimal(value.strip())
    except InvalidOperation:
        raise ValueError("Coordinates must be valid numbers.")

    if not coordinate.is_finite():
        raise ValueError("Coordinates must be finite numbers.")

    if coordinate < minimum or coordinate > maximum:
        raise ValueError(
            f"Coordinate must be between {minimum} and {maximum}."
        )

    return coordinate


@app.route("/locations")
def locations():
    search = request.args.get("search", "").strip()

    connection = get_db_connection()

    if connection is None:
        flash("Could not connect to the database.", "error")
        return redirect(url_for("dashboard"))

    cursor = connection.cursor(
        cursor_factory=psycopg2.extras.RealDictCursor
    )

    try:
        query = """
            SELECT
                l.location_id,
                l.state,
                l.district,
                l.city_or_village,
                l.area_name,
                l.latitude,
                l.longitude,
                COUNT(cl.citizen_id) AS citizen_count
            FROM locations l
            LEFT JOIN citizens_locations cl
                ON l.location_id = cl.location_id
        """

        params = []

        if search:
            query += """
                WHERE l.state ILIKE %s
                   OR l.district ILIKE %s
                   OR l.city_or_village ILIKE %s
                   OR l.area_name ILIKE %s
            """

            search_term = f"%{search}%"
            params = [search_term] * 4

        query += """
            GROUP BY l.location_id
            ORDER BY l.location_id DESC
        """

        cursor.execute(query, params)
        location_records = cursor.fetchall()

        return render_template(
            "locations.html",
            locations=location_records,
            search=search
        )

    except Exception as error:
        print("LOCATIONS ERROR:", repr(error))
        flash("Could not load locations.", "error")
        return redirect(url_for("dashboard"))

    finally:
        cursor.close()
        connection.close()


@app.route("/locations/add", methods=["GET", "POST"])
def add_location():
    if request.method == "POST":
        state = request.form.get("state", "").strip()
        district = request.form.get("district", "").strip()
        city = request.form.get("city_or_village", "").strip()
        area = request.form.get("area_name", "").strip()

        if not state or not district:
            flash("State and district are required.", "error")
            return render_template(
                "location_form.html",
                location=None
            )

        try:
            latitude = parse_coordinate(
                request.form.get("latitude", ""),
                Decimal("-90"),
                Decimal("90")
            )

            longitude = parse_coordinate(
                request.form.get("longitude", ""),
                Decimal("-180"),
                Decimal("180")
            )

        except ValueError as error:
            flash(str(error), "error")
            return render_template(
                "location_form.html",
                location=None
            )

        connection = get_db_connection()

        if connection is None:
            flash("Could not connect to the database.", "error")
            return redirect(url_for("locations"))

        cursor = connection.cursor()

        try:
            cursor.execute("""
                INSERT INTO locations
                    (
                        state,
                        district,
                        city_or_village,
                        area_name,
                        latitude,
                        longitude
                    )
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (
                state,
                district,
                city or None,
                area or None,
                latitude,
                longitude
            ))

            connection.commit()
            flash("Location registered successfully!", "success")

            return redirect(url_for("locations"))

        except Exception as error:
            connection.rollback()
            print("ADD LOCATION ERROR:", repr(error))
            flash("Could not register location.", "error")
            return redirect(url_for("add_location"))

        finally:
            cursor.close()
            connection.close()

    return render_template(
        "location_form.html",
        location=None
    )


@app.route(
    "/locations/edit/<int:location_id>",
    methods=["GET", "POST"]
)
def edit_location(location_id):
    connection = get_db_connection()

    if connection is None:
        flash("Could not connect to the database.", "error")
        return redirect(url_for("locations"))

    cursor = connection.cursor(
        cursor_factory=psycopg2.extras.RealDictCursor
    )

    try:
        if request.method == "POST":
            state = request.form.get("state", "").strip()
            district = request.form.get("district", "").strip()
            city = request.form.get("city_or_village", "").strip()
            area = request.form.get("area_name", "").strip()

            if not state or not district:
                flash("State and district are required.", "error")
                return redirect(
                    url_for("edit_location", location_id=location_id)
                )

            try:
                latitude = parse_coordinate(
                    request.form.get("latitude", ""),
                    Decimal("-90"),
                    Decimal("90")
                )

                longitude = parse_coordinate(
                    request.form.get("longitude", ""),
                    Decimal("-180"),
                    Decimal("180")
                )

            except ValueError as error:
                flash(str(error), "error")
                return redirect(
                    url_for("edit_location", location_id=location_id)
                )

            cursor.execute("""
                UPDATE locations
                SET state = %s,
                    district = %s,
                    city_or_village = %s,
                    area_name = %s,
                    latitude = %s,
                    longitude = %s
                WHERE location_id = %s
            """, (
                state,
                district,
                city or None,
                area or None,
                latitude,
                longitude,
                location_id
            ))

            if cursor.rowcount == 0:
                connection.rollback()
                flash("Location not found.", "error")
            else:
                connection.commit()
                flash("Location updated successfully!", "success")

            return redirect(url_for("locations"))

        cursor.execute("""
            SELECT *
            FROM locations
            WHERE location_id = %s
        """, (location_id,))

        location = cursor.fetchone()

        if not location:
            flash("Location not found.", "error")
            return redirect(url_for("locations"))

        return render_template(
            "location_form.html",
            location=location
        )

    except Exception as error:
        connection.rollback()
        print("EDIT LOCATION ERROR:", repr(error))
        flash("Could not process location.", "error")
        return redirect(url_for("locations"))

    finally:
        cursor.close()
        connection.close()


@app.route("/locations/<int:location_id>")
def location_detail(location_id):
    connection = get_db_connection()

    if connection is None:
        flash("Could not connect to the database.", "error")
        return redirect(url_for("locations"))

    cursor = connection.cursor(
        cursor_factory=psycopg2.extras.RealDictCursor
    )

    try:
        cursor.execute("""
            SELECT *
            FROM locations
            WHERE location_id = %s
        """, (location_id,))

        location = cursor.fetchone()

        if not location:
            flash("Location not found.", "error")
            return redirect(url_for("locations"))

        cursor.execute("""
            SELECT
                c.citizen_id,
                c.full_name,
                c.phone_number,
                c.email,
                c.status,
                cl.is_primary
            FROM citizens_locations cl
            JOIN citizens c
                ON cl.citizen_id = c.citizen_id
            WHERE cl.location_id = %s
            ORDER BY cl.is_primary DESC, c.full_name
        """, (location_id,))

        assigned_citizens = cursor.fetchall()

        cursor.execute("""
            SELECT
                c.citizen_id,
                c.full_name,
                c.phone_number
            FROM citizens c
            WHERE c.status = 'Active'
              AND NOT EXISTS (
                  SELECT 1
                  FROM citizens_locations cl
                  WHERE cl.citizen_id = c.citizen_id
                    AND cl.location_id = %s
              )
            ORDER BY c.full_name
        """, (location_id,))

        available_citizens = cursor.fetchall()

        return render_template(
            "location_detail.html",
            location=location,
            citizens=assigned_citizens,
            available_citizens=available_citizens
        )

    except Exception as error:
        print("LOCATION DETAIL ERROR:", repr(error))
        flash("Could not load location details.", "error")
        return redirect(url_for("locations"))

    finally:
        cursor.close()
        connection.close()


@app.route(
    "/locations/<int:location_id>/assign",
    methods=["POST"]
)
def assign_citizen(location_id):
    citizen_id = request.form.get("citizen_id")
    is_primary = request.form.get("is_primary") == "on"

    if not citizen_id:
        flash("Please select a citizen.", "error")
        return redirect(
            url_for("location_detail", location_id=location_id)
        )

    connection = get_db_connection()

    if connection is None:
        flash("Could not connect to the database.", "error")
        return redirect(url_for("locations"))

    cursor = connection.cursor()

    try:
        cursor.execute("""
            SELECT 1
            FROM locations
            WHERE location_id = %s
        """, (location_id,))

        if not cursor.fetchone():
            flash("Location not found.", "error")
            return redirect(url_for("locations"))

        cursor.execute("""
            SELECT 1
            FROM citizens
            WHERE citizen_id = %s
              AND status = 'Active'
        """, (citizen_id,))

        if not cursor.fetchone():
            flash("Select a valid active citizen.", "error")
            return redirect(
                url_for("location_detail", location_id=location_id)
            )

        # A citizen can have only one primary location.
        if is_primary:
            cursor.execute("""
                UPDATE citizens_locations
                SET is_primary = FALSE
                WHERE citizen_id = %s
            """, (citizen_id,))

        cursor.execute("""
            INSERT INTO citizens_locations
                (citizen_id, location_id, is_primary)
            VALUES (%s, %s, %s)
            ON CONFLICT (citizen_id, location_id)
            DO UPDATE SET is_primary = EXCLUDED.is_primary
        """, (
            citizen_id,
            location_id,
            is_primary
        ))

        connection.commit()
        flash("Citizen assigned successfully!", "success")

    except Exception as error:
        connection.rollback()
        print("ASSIGN CITIZEN ERROR:", repr(error))
        flash("Could not assign citizen.", "error")

    finally:
        cursor.close()
        connection.close()

    return redirect(
        url_for("location_detail", location_id=location_id)
    )


@app.route(
    "/locations/<int:location_id>/unassign/<int:citizen_id>",
    methods=["POST"]
)
def unassign_citizen(location_id, citizen_id):
    connection = get_db_connection()

    if connection is None:
        flash("Could not connect to the database.", "error")
        return redirect(url_for("locations"))

    cursor = connection.cursor()

    try:
        cursor.execute("""
            DELETE FROM citizens_locations
            WHERE location_id = %s
              AND citizen_id = %s
        """, (location_id, citizen_id))

        connection.commit()
        flash("Citizen removed from this location.", "success")

    except Exception as error:
        connection.rollback()
        print("UNASSIGN CITIZEN ERROR:", repr(error))
        flash("Could not remove citizen.", "error")

    finally:
        cursor.close()
        connection.close()

    return redirect(
        url_for("location_detail", location_id=location_id)
    )


# ==========================================
# RUN APPLICATION
# ==========================================


# ==========================================
# FLOOD ALERT MANAGEMENT
# ==========================================

VALID_RISK_LEVELS = ["Low", "Moderate", "High", "Critical"]


# VIEW ALL ALERTS
@app.route("/alerts")
def alerts():
    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("dashboard"))

    try:
        cursor = connection.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor
        )

        risk_filter = request.args.get("risk", "").strip()
        search = request.args.get("search", "").strip()

        if risk_filter not in VALID_RISK_LEVELS:
            risk_filter = ""

        cursor.execute("""
            SELECT
                a.alert_id,
                a.location_id,
                a.risk_level,
                a.alert_message,
                a.created_at,
                l.state,
                l.district,
                l.city_or_village,
                l.area_name
            FROM Alerts a
            JOIN Locations l ON a.location_id = l.location_id
            WHERE (%s = '' OR a.risk_level = %s)
            AND (
                %s = ''
                OR CONCAT_WS(' ',
                    l.state,
                    l.district,
                    l.city_or_village,
                    l.area_name
                ) ILIKE %s
            )
            ORDER BY a.created_at DESC
        """, (
            risk_filter,
            risk_filter,
            search,
            f"%{search}%"
        ))

        all_alerts = cursor.fetchall()

        cursor.close()

        return render_template(
            "alerts.html",
            alerts=all_alerts,
            risk_filter=risk_filter,
            search=search
        )

    except Exception as error:
        print("ALERT ERROR:", repr(error))
        flash("Unable to load flood alerts.", "error")
        return redirect(url_for("dashboard"))

    finally:
        connection.close()


# ADD NEW ALERT
@app.route("/alerts/add", methods=["GET", "POST"])
def add_alert():
    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("alerts"))

    try:
        cursor = connection.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor
        )

        if request.method == "POST":
            location_id = request.form.get("location_id", "").strip()
            risk_level = request.form.get("risk_level", "").strip()
            alert_message = request.form.get("alert_message", "").strip()

            if not location_id.isdigit():
                flash("Please select a valid location.", "error")

            elif risk_level not in VALID_RISK_LEVELS:
                flash("Please select a valid risk level.", "error")

            elif not alert_message:
                flash("Please enter an alert message.", "error")

            else:
                cursor.execute("""
                    SELECT location_id
                    FROM Locations
                    WHERE location_id = %s
                """, (int(location_id),))

                location = cursor.fetchone()

                if not location:
                    flash("Selected location does not exist.", "error")
                else:
                    cursor.execute("""
                        INSERT INTO Alerts
                            (location_id, risk_level, alert_message)
                        VALUES (%s, %s, %s)
                    """, (
                        int(location_id),
                        risk_level,
                        alert_message
                    ))

                    connection.commit()
                    flash("Flood alert created successfully!", "success")
                    cursor.close()
                    return redirect(url_for("alerts"))

        cursor.execute("""
            SELECT location_id, state, district,
                   city_or_village, area_name
            FROM Locations
            ORDER BY state, district
        """)

        locations = cursor.fetchall()
        cursor.close()

        return render_template(
            "alert_form.html",
            alert=None,
            locations=locations
        )

    except Exception as error:
        connection.rollback()
        print("ADD ALERT ERROR:", repr(error))
        flash("Unable to create flood alert.", "error")
        return redirect(url_for("alerts"))

    finally:
        connection.close()


# EDIT EXISTING ALERT
@app.route("/alerts/edit/<int:alert_id>", methods=["GET", "POST"])
def edit_alert(alert_id):
    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("alerts"))

    try:
        cursor = connection.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor
        )

        if request.method == "POST":
            location_id = request.form.get("location_id", "").strip()
            risk_level = request.form.get("risk_level", "").strip()
            alert_message = request.form.get("alert_message", "").strip()

            if not location_id.isdigit():
                flash("Please select a valid location.", "error")

            elif risk_level not in VALID_RISK_LEVELS:
                flash("Please select a valid risk level.", "error")

            elif not alert_message:
                flash("Please enter an alert message.", "error")

            else:
                cursor.execute("""
                    SELECT location_id
                    FROM Locations
                    WHERE location_id = %s
                """, (int(location_id),))

                location = cursor.fetchone()

                if not location:
                    flash("Selected location does not exist.", "error")
                else:
                    cursor.execute("""
                        UPDATE Alerts
                        SET location_id = %s,
                            risk_level = %s,
                            alert_message = %s
                        WHERE alert_id = %s
                    """, (
                        int(location_id),
                        risk_level,
                        alert_message,
                        alert_id
                    ))

                    connection.commit()
                    flash("Flood alert updated successfully!", "success")
                    cursor.close()
                    return redirect(url_for("alerts"))

        cursor.execute("""
            SELECT *
            FROM Alerts
            WHERE alert_id = %s
        """, (alert_id,))

        alert = cursor.fetchone()

        if not alert:
            cursor.close()
            flash("Flood alert not found.", "error")
            return redirect(url_for("alerts"))

        cursor.execute("""
            SELECT location_id, state, district,
                   city_or_village, area_name
            FROM Locations
            ORDER BY state, district
        """)

        locations = cursor.fetchall()
        cursor.close()

        return render_template(
            "alert_form.html",
            alert=alert,
            locations=locations
        )

    except Exception as error:
        connection.rollback()
        print("EDIT ALERT ERROR:", repr(error))
        flash("Unable to edit flood alert.", "error")
        return redirect(url_for("alerts"))

    finally:
        connection.close()


# ==========================================
# NOTIFICATION / MESSAGE MANAGEMENT
# ==========================================

VALID_CHANNELS = ["SMS", "Email", "Web Push"]


# VIEW ALL MESSAGES
@app.route("/messages")
def messages():
    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("dashboard"))

    try:
        cursor = connection.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor
        )

        cursor.execute("""
            SELECT
                m.message_id,
                m.alert_id,
                m.message_content,
                m.delivery_channel,
                m.created_at,
                a.risk_level,
                l.state,
                l.district,
                COUNT(md.delivery_id) AS total_recipients,
                COUNT(md.delivery_id) FILTER (
                    WHERE md.delivery_status = 'Pending'
                ) AS pending_count,
                COUNT(md.delivery_id) FILTER (
                    WHERE md.delivery_status = 'Sent'
                ) AS sent_count,
                COUNT(md.delivery_id) FILTER (
                    WHERE md.delivery_status = 'Failed'
                ) AS failed_count
            FROM Messages m
            JOIN Alerts a ON m.alert_id = a.alert_id
            JOIN Locations l ON a.location_id = l.location_id
            LEFT JOIN Messages_Deliveries md
                ON m.message_id = md.message_id
            GROUP BY
                m.message_id,
                a.risk_level,
                l.state,
                l.district
            ORDER BY m.created_at DESC
        """)

        all_messages = cursor.fetchall()
        cursor.close()

        return render_template(
            "messages.html",
            messages=all_messages
        )

    except Exception as error:
        print("MESSAGE ERROR:", repr(error))
        flash("Unable to load messages.", "error")
        return redirect(url_for("dashboard"))

    finally:
        connection.close()


# CREATE NEW MESSAGE
@app.route("/messages/add", methods=["GET", "POST"])
def add_message():
    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("messages"))

    try:
        cursor = connection.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor
        )

        if request.method == "POST":

            alert_id = request.form.get("alert_id", "").strip()
            delivery_channel = request.form.get(
                "delivery_channel", ""
            ).strip()
            message_content = request.form.get(
                "message_content", ""
            ).strip()

            citizen_ids = request.form.getlist("citizen_ids")

            if not alert_id.isdigit():
                flash("Please select a valid flood alert.", "error")

            elif delivery_channel not in VALID_CHANNELS:
                flash("Please select a valid delivery channel.", "error")

            elif not message_content:
                flash("Please enter the notification message.", "error")

            elif not citizen_ids:
                flash("Please select at least one citizen.", "error")

            elif not all(citizen_id.isdigit() for citizen_id in citizen_ids):
                flash("Invalid citizen selection.", "error")

            else:
                selected_ids = list(set(int(cid) for cid in citizen_ids))

                cursor.execute("""
                    SELECT alert_id
                    FROM Alerts
                    WHERE alert_id = %s
                """, (int(alert_id),))

                selected_alert = cursor.fetchone()

                cursor.execute("""
                    SELECT citizen_id
                    FROM Citizens
                    WHERE citizen_id = ANY(%s)
                    AND status = 'Active'
                """, (selected_ids,))

                valid_citizens = cursor.fetchall()
                valid_ids = [row["citizen_id"] for row in valid_citizens]

                if not selected_alert:
                    flash("Selected flood alert does not exist.", "error")

                elif len(valid_ids) != len(selected_ids):
                    flash(
                        "One or more selected citizens are unavailable or inactive.",
                        "error"
                    )

                else:
                    cursor.execute("""
                        INSERT INTO Messages (
                            alert_id,
                            message_content,
                            delivery_channel
                        )
                        VALUES (%s, %s, %s)
                        RETURNING message_id
                    """, (
                        int(alert_id),
                        message_content,
                        delivery_channel
                    ))

                    new_message = cursor.fetchone()
                    message_id = new_message["message_id"]

                    cursor.executemany("""
                        INSERT INTO Messages_Deliveries (
                            message_id,
                            citizen_id,
                            delivery_status
                        )
                        VALUES (%s, %s, 'Pending')
                    """, [
                        (message_id, citizen_id)
                        for citizen_id in valid_ids
                    ])

                    connection.commit()

                    flash(
                        "Notification created and delivery records generated successfully!",
                        "success"
                    )

                    cursor.close()
                    return redirect(url_for("messages"))

        # GET FLOOD ALERTS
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
            FROM Alerts a
            JOIN Locations l ON a.location_id = l.location_id
            ORDER BY a.created_at DESC
        """)

        available_alerts = cursor.fetchall()

        # GET ACTIVE CITIZENS
        cursor.execute("""
            SELECT citizen_id, full_name, phone_number, email
            FROM Citizens
            WHERE status = 'Active'
            ORDER BY full_name
        """)

        available_citizens = cursor.fetchall()

        cursor.close()

        return render_template(
            "message_form.html",
            alerts=available_alerts,
            citizens=available_citizens
        )

    except Exception as error:
        connection.rollback()
        print("ADD MESSAGE ERROR:", repr(error))
        flash("Unable to create notification.", "error")
        return redirect(url_for("messages"))

    finally:
        connection.close()




# ==========================================
# FLOOD RISK PREDICTION
# ==========================================

@app.route("/predict", methods=["GET", "POST"])
def predict_flood():

    connection = get_db_connection()

    if connection is None:
        flash("Could not connect to the database.", "error")
        return redirect(url_for("dashboard"))

    try:
        cursor = connection.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor
        )

        # GET: Display the prediction form
        if request.method == "GET":

            cursor.execute("""
                SELECT location_id, state, district,
                       city_or_village, area_name
                FROM Locations
                ORDER BY state, district
            """)

            locations = cursor.fetchall()

            return render_template(
                "prediction.html",
                locations=locations
            )

        # POST: Process environmental measurements

        location_id = request.form.get("location_id")

        if not location_id or not location_id.isdigit():
            flash("Please select a valid location.", "error")
            return redirect(url_for("predict_flood"))

        location_id = int(location_id)

        # Validate that the selected location exists
        cursor.execute("""
            SELECT *
            FROM Locations
            WHERE location_id = %s
        """, (location_id,))

        location = cursor.fetchone()

        if not location:
            flash("Selected location was not found.", "error")
            return redirect(url_for("predict_flood"))

        # Read and validate measurements
        fields = {
            "rainfall_3h_mm": (0, 1000),
            "rainfall_24h_mm": (0, 1000),
            "river_level_m": (0, 100),
            "soil_moisture_pct": (0, 100),
            "temperature_c": (-50, 70),
            "humidity_pct": (0, 100)
        }

        measurements = {}

        for field, limits in fields.items():

            raw_value = request.form.get(field, "").strip()

            try:
                value = float(raw_value)
            except (ValueError, TypeError):
                raise ValueError(
                    f"Please enter a valid value for {field}."
                )

            if not math.isfinite(value):
                raise ValueError(
                    f"Invalid value for {field}."
                )

            if not limits[0] <= value <= limits[1]:
                raise ValueError(
                    f"{field} is outside the allowed range."
                )

            measurements[field] = value

        if (
            measurements["rainfall_3h_mm"]
            > measurements["rainfall_24h_mm"]
        ):
            raise ValueError(
                "Three-hour rainfall cannot exceed "
                "24-hour rainfall."
            )

        # Run the trained Random Forest model
        result = predict_flood_risk(
            **measurements
        )

        risk_level = result["risk_level"]
        confidence = result["confidence"]

        # Save environmental readings
        cursor.execute("""
            INSERT INTO Environmental_Readings (
                location_id,
                rainfall_3h_mm,
                rainfall_24h_mm,
                river_level_m,
                soil_moisture_pct,
                temperature_c,
                humidity_pct
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING reading_id
        """, (
            location_id,
            measurements["rainfall_3h_mm"],
            measurements["rainfall_24h_mm"],
            measurements["river_level_m"],
            measurements["soil_moisture_pct"],
            measurements["temperature_c"],
            measurements["humidity_pct"]
        ))

        reading = cursor.fetchone()
        reading_id = reading["reading_id"]

        # Save the machine learning prediction
        cursor.execute("""
            INSERT INTO Flood_Predictions (
                reading_id,
                predicted_risk,
                confidence,
                model_version
            )
            VALUES (%s, %s, %s, %s)
        """, (
            reading_id,
            risk_level,
            confidence,
            "Random Forest Classifier"
        ))

        # Generate an alert for High or Critical predictions
        alert_created = False

        if risk_level in ["High", "Critical"]:

            alert_message = (
                f"{risk_level} flood risk detected at "
                f"{location['district']}, "
                f"{location['state']}. "
                f"Please monitor local conditions "
                f"and follow official safety guidance."
            )

            cursor.execute("""
                INSERT INTO Alerts (
                    location_id,
                    risk_level,
                    alert_message
                )
                VALUES (%s, %s, %s)
            """, (
                location_id,
                risk_level,
                alert_message
            ))

            alert_created = True

        # Commit all database changes
        connection.commit()

        return render_template(
            "prediction_result.html",
            result=result,
            measurements=measurements,
            location=location,
            reading_id=reading_id,
            alert_created=alert_created
        )

    except ValueError as error:

        connection.rollback()
        flash(str(error), "error")

        return redirect(url_for("predict_flood"))

    except Exception as error:

        connection.rollback()

        print("PREDICTION ERROR:", repr(error))

        flash(
            "An error occurred while generating the prediction.",
            "error"
        )

        return redirect(url_for("predict_flood"))

    finally:
        connection.close()




# ==========================================
# FLOOD PREDICTION HISTORY
# ==========================================

@app.route("/prediction-history")
def prediction_history():

    connection = get_db_connection()

    if connection is None:
        flash("Could not connect to the database.", "error")
        return redirect(url_for("dashboard"))

    try:
        cursor = connection.cursor(
            cursor_factory=psycopg2.extras.RealDictCursor
        )

        cursor.execute("""
            SELECT
                fp.prediction_id,
                fp.predicted_risk,
                fp.confidence,
                fp.model_version,
                fp.predicted_at,

                er.reading_id,
                er.rainfall_3h_mm,
                er.rainfall_24h_mm,
                er.river_level_m,
                er.soil_moisture_pct,
                er.temperature_c,
                er.humidity_pct,

                l.state,
                l.district,
                l.city_or_village,
                l.area_name

            FROM Flood_Predictions fp

            JOIN Environmental_Readings er
                ON fp.reading_id = er.reading_id

            JOIN Locations l
                ON er.location_id = l.location_id

            ORDER BY fp.predicted_at DESC
        """)

        predictions = cursor.fetchall()

        return render_template(
            "prediction_history.html",
            predictions=predictions
        )

    except Exception as error:
        print("PREDICTION HISTORY ERROR:", repr(error))
        flash("Could not load prediction history.", "error")
        return redirect(url_for("dashboard"))

    finally:
        connection.close()




if __name__ == "__main__":
    app.run(debug=True)
